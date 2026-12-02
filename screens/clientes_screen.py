import customtkinter as ctk
from database.sqlite_compat import sqlite3
from database.db_manager import get_connection
from datetime import datetime, timedelta
from tkinter import messagebox
from PIL import Image
import os

# Tenta importar o Plugin do WhatsApp
try:
    from plugins.whatsapp import WhatsAppPlugin
    PLUGIN_WHATSAPP_ATIVO = True
except ImportError:
    PLUGIN_WHATSAPP_ATIVO = False

from screens.theme import *
from utils.admin_auth import verify_admin_pin

class ClientesScreen(ctk.CTkFrame):
    SCREEN_KEY = "clientes"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.edit_mode = False
        self.filtro_atual = "Todos"

        self.wp_plugin = WhatsAppPlugin(self.master) if PLUGIN_WHATSAPP_ATIVO else None
        self.icons_path = os.path.join(os.path.dirname(__file__), '..', 'icons')
        
        self.whatsapp_icon = None
        if PLUGIN_WHATSAPP_ATIVO:
            try:
                icon_path = os.path.join(self.icons_path, 'whatsappwhite.png')
                pil_icon = Image.open(icon_path).convert("RGBA")
                self.whatsapp_icon = ctk.CTkImage(pil_icon, size=(24, 24))
            except:
                self.whatsapp_icon = None

        # ==========================================================
        # TOPO (Título e Barra de Ações)
        # ==========================================================
        top_frame, actions_frame = create_page_header(
            self, "Gestão de clientes", "Cadastro, histórico e relacionamento"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))
        self.btn_edit = create_button(
            actions_frame, "Editar", self.toggle_edit_mode, width=90
        )
        self.btn_edit.pack(side="right", padx=(8, 0))
        self.btn_voltar = create_button(
            actions_frame, "Voltar", self.go_back, width=90
        )
        self.btn_voltar.pack(side="right", padx=(8, 0))
        
        # Filtros e Busca
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=30, pady=(0, 10))
        
        self.combo_filtro = ctk.CTkOptionMenu(search_frame, values=["Todos", "Com Plano Ativo", "Sem Plano", "Arquivados"], width=130,
                                              fg_color=COR_CARD, button_color=COR_CARD, dropdown_fg_color=COR_CARD,
                                              command=self.filtrar_clientes)
        self.combo_filtro.pack(side="left", padx=5)
        
        self.entry_pesquisa = ctk.CTkEntry(search_frame, width=200, placeholder_text="Buscar cliente por nome...", fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_pesquisa.pack(side="left", padx=5)
        self.entry_pesquisa.bind("<KeyRelease>", self.carregar_clientes)
        
        create_button(
            search_frame, "Novo cliente", self.abrir_cadastro_cliente,
            variant="primary", width=130,
        ).pack(side="left", padx=5)

        # ==========================================================
        # LISTA DE CLIENTES
        # ==========================================================
        self.lista_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.lista_frame.pack(fill="both", expand=True, padx=30, pady=10)
        
        self.carregar_clientes()

    def toggle_edit_mode(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Acesso de Edição")
        modal.geometry("300x200")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        
        ctk.CTkLabel(modal, text="Digite o PIN do administrador para editar:", font=("Segoe UI", 14)).pack(pady=20)
        entry_senha = ctk.CTkEntry(modal, placeholder_text="PIN", show="*")
        entry_senha.pack(pady=10)
        
        def check_pass():
            if verify_admin_pin(entry_senha.get()):
                modal.destroy()
                self.edit_mode = not self.edit_mode
                self.btn_edit.configure(fg_color=COR_VERDE if self.edit_mode else COR_CINZA_BOTAO, text="✏️ Ativo" if self.edit_mode else "✏️ Editar")
                self.carregar_clientes()
            else:
                messagebox.showerror(
                    "Acesso não autorizado",
                    "PIN incorreto ou ainda não configurado. Configure-o em Configurações.",
                    parent=modal,
                )
                
        ctk.CTkButton(modal, text="Confirmar", fg_color=COR_VERMELHO, command=check_pass).pack(pady=10)

    def filtrar_clientes(self, filtro):
        self.filtro_atual = filtro
        self.carregar_clientes()

    def carregar_clientes(self, event=None):
        for widget in self.lista_frame.winfo_children():
            widget.destroy()
            
        termo = self.entry_pesquisa.get().strip()
        filtro = self.filtro_atual
        
        conn = get_connection()
        cursor = conn.cursor()
        
        # Lógica de filtro
        filtro_sql = ""
        ativo = 1
        if filtro == "Com Plano Ativo":
            filtro_sql = "AND cp.cliente_id IS NOT NULL"
        elif filtro == "Sem Plano":
            filtro_sql = "AND cp.cliente_id IS NULL"
        elif filtro == "Arquivados":
            ativo = 0
            
        query = f'''
            SELECT c.id, c.nome, c.telefone, cp.plano, cp.usos_restantes,
                   cp.data_vencimento, COALESCE(h.total_visitas, 0),
                   COALESCE(h.total_gasto, 0), h.ultima_visita
            FROM clientes c
            LEFT JOIN (
                SELECT cp.cliente_id, GROUP_CONCAT(p.nome, ', ') AS plano,
                       SUM(cp.usos_restantes) AS usos_restantes,
                       MAX(cp.data_vencimento) AS data_vencimento
                FROM clientes_planos cp
                JOIN planos p ON p.id = cp.plano_id
                WHERE cp.status = 'Ativo' AND cp.usos_restantes > 0
                GROUP BY cp.cliente_id
            ) cp ON cp.cliente_id = c.id
            LEFT JOIN (
                SELECT cliente_id, COUNT(*) AS total_visitas,
                       SUM(valor_cobrado_total) AS total_gasto,
                       MAX(data) AS ultima_visita
                FROM atendimentos WHERE ativo = 1 GROUP BY cliente_id
            ) h ON h.cliente_id = c.id
            WHERE c.ativo = ? AND c.nome LIKE ? {filtro_sql}
            ORDER BY c.nome ASC
        '''
        cursor.execute(query, (ativo, f'%{termo}%'))
        clientes = cursor.fetchall()
        conn.close()
        
        if not clientes:
            create_empty_state(
                self.lista_frame,
                "Nenhum cliente encontrado",
                "Altere a busca ou o filtro para ver outros cadastros.",
            ).pack(fill="x", padx=12, pady=20)
            return

        for row in clientes:
            c_id, nome, telefone, plano, usos, vencimento, total_visitas, total_gasto, ultima_visita = row
            
            card = create_card(self.lista_frame)
            card.pack(fill="x", pady=5, padx=5)
            
            info_col = ctk.CTkFrame(card, fg_color="transparent")
            info_col.pack(side="left", padx=15, pady=10, fill="x", expand=True)
            
            is_archived = self.filtro_atual == "Arquivados"
            if self.edit_mode and not is_archived:
                entry_nome = ctk.CTkEntry(info_col, width=250, fg_color=COR_FUNDO, border_color=COR_VERDE, text_color=COR_TEXTO)
                entry_nome.insert(0, nome)
                entry_nome.pack(anchor="w", pady=(0, 2))
                entry_nome.bind("<Return>", lambda e, i=c_id, n=entry_nome: self.salvar_nome(i, n))
                entry_nome.bind("<FocusOut>", lambda e, i=c_id, n=entry_nome: self.salvar_nome(i, n))
            else:
                ctk.CTkLabel(info_col, text=nome, font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO).pack(anchor="w")
            
            if self.edit_mode and not is_archived:
                entry_tel = ctk.CTkEntry(info_col, width=200, fg_color=COR_FUNDO, border_color=COR_VERDE, text_color=COR_TEXTO)
                entry_tel.insert(0, telefone if telefone else "")
                entry_tel.pack(anchor="w")
                entry_tel.bind("<Return>", lambda e, i=c_id, t=entry_tel: self.salvar_telefone(i, t))
                entry_tel.bind("<FocusOut>", lambda e, i=c_id, t=entry_tel: self.salvar_telefone(i, t))
            else:
                ctk.CTkLabel(info_col, text=f"📞 {telefone if telefone else 'Sem telefone'}", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w")
            
            if plano:
                ctk.CTkLabel(info_col, text=f"📋 {plano} | Usos: {usos} | Vence: {vencimento}", font=("Segoe UI", 12), text_color=COR_AMARELO).pack(anchor="w", pady=2)
            else:
                ctk.CTkLabel(info_col, text="🟢 Sem plano ativo", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", pady=2)

            # Card de Informações
            info_card = create_card(
                card,
                fg_color=COR_CARD_ELEVADO,
                corner_radius=RAIO_CONTROLE,
                border_width=0,
            )
            info_card.pack(fill="x", padx=15, pady=(0, 10))
            
            total_gasto = total_gasto or 0.0
            ultima_visita = ultima_visita if ultima_visita else "Nunca"
            
            row_info = ctk.CTkFrame(info_card, fg_color="transparent")
            row_info.pack(fill="x", padx=10, pady=5)
            
            ctk.CTkLabel(row_info, text=f"🕒 Última visita: {ultima_visita}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=5)
            ctk.CTkLabel(row_info, text=f"📊 Total de visitas: {total_visitas}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=15)
            ctk.CTkLabel(row_info, text=f"💰 Gasto total: R$ {total_gasto:.2f}", font=("Segoe UI", 11, "bold"), text_color=COR_VERDE).pack(side="right", padx=5)

            # Ações
            actions_col = ctk.CTkFrame(card, fg_color="transparent")
            actions_col.pack(side="right", padx=15, pady=15)
            
            if self.filtro_atual == "Arquivados":
                ctk.CTkButton(
                    actions_col,
                    text="Reativar",
                    width=90,
                    fg_color=COR_VERDE,
                    command=lambda item=c_id: self.reativar_cliente(item),
                ).pack(side="left", padx=2)
            elif PLUGIN_WHATSAPP_ATIVO and telefone and self.whatsapp_icon:
                ctk.CTkButton(actions_col, text="", image=self.whatsapp_icon, width=35, fg_color=COR_WHATSAPP, 
                              command=lambda n=nome, t=telefone: self.enviar_whatsapp(n, t)).pack(side="left", padx=2)

            if self.filtro_atual != "Arquivados" and plano:
                ctk.CTkButton(actions_col, text="🔄 Renovar", width=90, fg_color=COR_AMARELO, text_color=COR_PRETO,
                              command=lambda i=c_id, n=nome: self.renovar_plano(i, n)).pack(side="left", padx=2)
            elif self.filtro_atual != "Arquivados":
                # Botão "Assinar Plano" para quem não tem
                ctk.CTkButton(actions_col, text="➕ Assinar", width=90, fg_color=COR_VERDE,
                              command=lambda i=c_id, n=nome: self.renovar_plano(i, n)).pack(side="left", padx=2)
            
            if self.filtro_atual != "Arquivados":
                ctk.CTkButton(
                    actions_col,
                    text="Arquivar",
                    width=85,
                    fg_color=COR_VERMELHO,
                    command=lambda i=c_id, n=nome: self.remover_cliente(i, n),
                ).pack(side="left", padx=2)

    def salvar_nome(self, cliente_id, entry):
        novo_nome = entry.get().strip()
        if novo_nome:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('UPDATE clientes SET nome = ? WHERE id = ?', (novo_nome, cliente_id))
            conn.commit()
            conn.close()

    def salvar_telefone(self, cliente_id, entry):
        novo_tel = entry.get().strip()
        if novo_tel:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('UPDATE clientes SET telefone = ? WHERE id = ?', (novo_tel, cliente_id))
            conn.commit()
            conn.close()

    def abrir_cadastro_cliente(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Novo Cliente")
        modal.geometry("400x300")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        
        ctk.CTkLabel(modal, text="CADASTRAR CLIENTE", font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO).pack(pady=15)
        
        ctk.CTkLabel(modal, text="Nome do Cliente:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_nome = ctk.CTkEntry(modal, width=300, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_nome.pack(pady=5, padx=20)
        
        ctk.CTkLabel(modal, text="Telefone (Obrigatório):", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_tel = ctk.CTkEntry(modal, width=300, fg_color=COR_CARD, border_color=COR_BORDA, placeholder_text="(11) 99999-9999")
        entry_tel.pack(pady=5, padx=20)
        
        def salvar_cliente():
            nome = entry_nome.get().strip()
            tel = entry_tel.get().strip()
            if not nome:
                messagebox.showerror("Erro", "O nome do cliente é obrigatório.")
                return
            if not tel:
                messagebox.showerror("Erro", "O telefone do cliente é obrigatório.")
                return
            conn = get_connection()
            cursor = conn.cursor()
            try:
                exists = cursor.execute(
                    "SELECT 1 FROM clientes WHERE ativo = 1 "
                    "AND nome = ? COLLATE NOCASE LIMIT 1",
                    (nome,),
                ).fetchone()
                if exists:
                    messagebox.showerror(
                        "Cliente já cadastrado",
                        "Já existe um cliente ativo com esse nome.",
                        parent=modal,
                    )
                    return
                cursor.execute(
                    "INSERT INTO clientes (nome, telefone) VALUES (?, ?)",
                    (nome, tel),
                )
                conn.commit()
            except sqlite3.Error as error:
                conn.rollback()
                messagebox.showerror(
                    "Erro ao cadastrar cliente", str(error), parent=modal
                )
                return
            finally:
                conn.close()
            modal.destroy()
            self.carregar_clientes()
            
        ctk.CTkButton(modal, text="Salvar", fg_color=COR_VERDE, width=200, command=salvar_cliente).pack(pady=15)

    def remover_cliente(self, cliente_id, nome_cliente):
        modal_senha = ctk.CTkToplevel(self)
        modal_senha.title("Arquivar cliente")
        modal_senha.geometry("300x200")
        modal_senha.attributes("-topmost", True)
        modal_senha.grab_set()
        modal_senha.configure(fg_color=COR_FUNDO)
        
        ctk.CTkLabel(modal_senha, text=f"Arquivar cliente: {nome_cliente}?", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(pady=(20, 5))
        ctk.CTkLabel(modal_senha, text="Digite o PIN do administrador:", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack()
        entry_senha = ctk.CTkEntry(modal_senha, placeholder_text="PIN", show="*", width=200, fg_color=COR_CARD)
        entry_senha.pack(pady=10)
        
        def confirmar_remocao():
            if not verify_admin_pin(entry_senha.get()):
                messagebox.showerror("Acesso não autorizado", "PIN incorreto ou não configurado.", parent=modal_senha)
                return
            
            conn = get_connection()
            try:
                conn.execute(
                    "UPDATE clientes SET ativo = 0 WHERE id = ? AND ativo = 1",
                    (cliente_id,),
                )
                if conn.total_changes != 1:
                    raise ValueError("O cliente já foi arquivado ou não existe.")
                conn.execute(
                    "INSERT INTO audit_log "
                    "(evento, entidade, entidade_id, detalhe, criado_em) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        "arquivamento",
                        "cliente",
                        cliente_id,
                        f"Cliente {nome_cliente} arquivado; histórico preservado.",
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
                conn.commit()
                modal_senha.destroy()
                self.carregar_clientes()
                messagebox.showinfo(
                    "Cliente arquivado",
                    f"{nome_cliente} foi arquivado. O histórico e os pagamentos foram preservados.",
                )
            except Exception as e:
                conn.rollback()
                messagebox.showerror("Erro", f"Falha ao remover: {str(e)}")
            finally:
                conn.close()
                
        ctk.CTkButton(modal_senha, text="Arquivar", fg_color=COR_VERMELHO, command=confirmar_remocao).pack(pady=10)

    def reativar_cliente(self, cliente_id):
        if not messagebox.askyesno(
            "Reativar cliente",
            "O cliente voltará a aparecer nas buscas e poderá ser selecionado.",
            parent=self,
        ):
            return
        modal = ctk.CTkToplevel(self)
        modal.title("Autorizar reativação")
        modal.geometry("330x170")
        modal.transient(self.winfo_toplevel())
        modal.grab_set()
        ctk.CTkLabel(
            modal, text="PIN do administrador", text_color=COR_TEXTO_SECUNDARIO
        ).pack(pady=(20, 8))
        pin_entry = ctk.CTkEntry(modal, show="*", placeholder_text="PIN")
        pin_entry.pack(padx=20, fill="x")

        def confirm():
            if not verify_admin_pin(pin_entry.get()):
                messagebox.showerror("Acesso não autorizado", "PIN inválido.", parent=modal)
                return
            modal.destroy()
            self._reativar_cliente_confirmado(cliente_id)

        ctk.CTkButton(
            modal, text="Reativar", fg_color=COR_VERDE, command=confirm
        ).pack(pady=14)
        pin_entry.bind("<Return>", lambda _event: confirm())

    def _reativar_cliente_confirmado(self, cliente_id):
        conn = get_connection()
        try:
            conn.execute(
                "UPDATE clientes SET ativo = 1 WHERE id = ? AND ativo = 0",
                (cliente_id,),
            )
            conn.execute(
                "INSERT INTO audit_log "
                "(evento, entidade, entidade_id, detalhe, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    "reativação",
                    "cliente",
                    cliente_id,
                    "Cliente reativado.",
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()
        except Exception as error:
            conn.rollback()
            messagebox.showerror("Erro", f"Não foi possível reativar o cliente: {error}")
            return
        finally:
            conn.close()
        self.filtro_atual = "Todos"
        self.combo_filtro.set("Todos")
        self.carregar_clientes()

    def enviar_whatsapp(self, nome, telefone):
        if self.wp_plugin:
            self.wp_plugin.abrir_modal_whatsapp(numero_predefinido=telefone, nome_cliente=nome)

    def renovar_plano(self, cliente_id, nome_cliente):
        modal = ctk.CTkToplevel(self)
        modal.title(f"Gerenciar Plano - {nome_cliente}")
        modal.geometry("350x250")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        
        ctk.CTkLabel(modal, text="GERENCIAR PLANO", font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO).pack(pady=15)
        ctk.CTkLabel(modal, text=f"Cliente: {nome_cliente}", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack()
        
        ctk.CTkLabel(modal, text="Selecione o plano:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(pady=(15, 5))
        
        # CARREGA OS PLANOS DO BANCO
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, preco FROM planos ORDER BY preco')
        planos = cursor.fetchall()
        conn.close()
        
        opcoes_planos = [f"{p[1]} - R$ {p[2]:.2f}" for p in planos]
        combo_plano = ctk.CTkOptionMenu(modal, values=opcoes_planos, fg_color=COR_CARD, dropdown_fg_color=COR_CARD)
        combo_plano.pack()
        planos_dict = {f"{p[1]} - R$ {p[2]:.2f}": p[0] for p in planos}
        
        def confirmar_renovacao():
            plano_selecionado = combo_plano.get()
            if not plano_selecionado:
                messagebox.showerror("Erro", "Selecione um plano.")
                return
            
            plano_id = planos_dict[plano_selecionado]
            
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT preco FROM planos WHERE id = ?', (plano_id,))
            preco = cursor.fetchone()[0]
            
            try:
                hoje = datetime.now().date()
                vencimento = hoje + timedelta(days=30)
                cursor.execute('''
                    INSERT INTO clientes_planos (cliente_id, plano_id, data_contratacao, data_vencimento, usos_restantes, status)
                    VALUES (?, ?, ?, ?, 4, 'Ativo')
                ''', (cliente_id, plano_id, hoje.isoformat(), vencimento.isoformat()))
                conn.commit()
                modal.destroy()
                self.carregar_clientes()
                messagebox.showinfo("Sucesso", f"Plano ativado/renovado para {nome_cliente}!")
            except Exception as e:
                conn.rollback()
                messagebox.showerror("Erro", str(e))
            finally:
                conn.close()
                
        ctk.CTkButton(modal, text="Confirmar", fg_color=COR_VERDE, width=200, command=confirmar_renovacao).pack(pady=20)

    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
