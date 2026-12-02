import customtkinter as ctk
from database.db_manager import get_connection
from datetime import datetime, timedelta
from tkinter import messagebox

from screens.theme import *


class PendentesScreen(ctk.CTkFrame):
    SCREEN_KEY = "pendencias"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)

        # ==========================================================
        # TOPO
        # ==========================================================
        top_frame, header_actions = create_page_header(
            self, "Pendências e devedores", "Valores em aberto, recebimentos e vencimentos"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))

        create_button(
            header_actions, "Voltar", self.go_back, width=80
        ).pack(side="right")

        # ==========================================================
        # FILTROS
        # ==========================================================
        filter_frame = ctk.CTkFrame(self, fg_color="transparent")
        filter_frame.pack(fill="x", padx=30, pady=5)

        ctk.CTkLabel(filter_frame, text="Filtrar:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        
        self.combo_filtro = ctk.CTkOptionMenu(
            filter_frame,
            values=["Todos", "Pendentes", "Pagos", "Vencidos"],
            fg_color=COR_CARD,
            button_color=COR_CARD,
            dropdown_fg_color=COR_CARD,
            width=120,
            command=self.carregar_pendentes
        )
        self.combo_filtro.pack(side="left", padx=5)

        create_button(
            filter_frame, "Atualizar", self.carregar_pendentes,
            variant="blue", width=100,
        ).pack(side="left", padx=10)

        create_button(
            filter_frame, "Novo pendente", self.abrir_novo_pendente,
            variant="primary", width=150,
        ).pack(side="right")

        # ==========================================================
        # LISTA DE PENDENTES
        # ==========================================================
        self.lista_frame = ctk.CTkScrollableFrame(self, fg_color=COR_CARD, corner_radius=12,
                                                   border_width=1, border_color=COR_BORDA)
        self.lista_frame.pack(fill="both", expand=True, padx=30, pady=15)

        # Toast
        self.toast_label = ctk.CTkLabel(self, text="", fg_color=COR_CARD, corner_radius=10,
                                        padx=20, pady=10, border_width=1, border_color=COR_BORDA)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.toast_label.place_forget()
        self.after_id = None

        self.carregar_pendentes()

    def carregar_pendentes(self, *args):
        """Carrega a lista de pendentes"""
        for widget in self.lista_frame.winfo_children():
            widget.destroy()

        filtro = self.combo_filtro.get()
        hoje = datetime.now().date()

        conn = get_connection()
        cursor = conn.cursor()

        query = '''
            SELECT p.id, p.cliente_nome, p.descricao, p.valor, p.data_pendente, 
                   p.data_prevista, p.status, b.nome as barbeiro
            FROM pendentes p
            LEFT JOIN barbeiros b ON p.barbeiro_id = b.id
            WHERE 1=1
        '''
        params = []

        if filtro == "Pendentes":
            query += " AND p.status = 'Pendente'"
        elif filtro == "Pagos":
            query += " AND p.status = 'Pago'"
        elif filtro == "Vencidos":
            query += " AND p.status = 'Pendente' AND date(p.data_prevista) < date(?)"
            params.append(hoje.isoformat())

        query += " ORDER BY p.data_prevista ASC, p.data_pendente DESC"

        cursor.execute(query, params)
        pendentes = cursor.fetchall()
        conn.close()

        if not pendentes:
            create_empty_state(
                self.lista_frame,
                "Nenhuma pendência encontrada",
                "Tente outro filtro ou registre um novo valor pendente.",
            ).pack(fill="x", padx=12, pady=20)
            return

        # Cabeçalho
        header = ctk.CTkFrame(self.lista_frame, fg_color=COR_CARD)
        header.pack(fill="x", pady=2)
        ctk.CTkLabel(header, text="Cliente", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=120).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Descrição", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=150).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Valor", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=80).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Data", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=100).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Previsto", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=100).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Status", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=80).pack(side="left", padx=5)
        ctk.CTkLabel(header, text="Barbeiro", font=("Segoe UI", 10, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=100).pack(side="left", padx=5)

        for pendente in pendentes:
            p_id, cliente, descricao, valor, data_pendente, data_prevista, status, barbeiro = pendente

            # Cor do status
            if status == "Pago":
                cor_status = COR_VERDE
                status_text = "✅ Pago"
            else:
                # Verifica se venceu
                if data_prevista and datetime.strptime(data_prevista, "%Y-%m-%d").date() < hoje:
                    cor_status = COR_VERMELHO
                    status_text = "🔴 Vencido"
                else:
                    cor_status = COR_AMARELO
                    status_text = "⏳ Pendente"

            card = create_card(
                self.lista_frame,
                fg_color=COR_CARD_ELEVADO,
                corner_radius=RAIO_CONTROLE,
                border_width=0,
            )
            card.pack(fill="x", pady=2)

            ctk.CTkLabel(card, text=cliente, font=("Segoe UI", 12), text_color=COR_TEXTO,
                         width=120).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=descricao, font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO,
                         width=150).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=f"R$ {valor:.2f}", font=("Segoe UI", 12, "bold"),
                         text_color=COR_VERDE, width=80).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=data_pendente, font=("Segoe UI", 10), text_color=COR_TEXTO_DISCRETO,
                         width=100).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=data_prevista or "---", font=("Segoe UI", 10), text_color=COR_TEXTO_DISCRETO,
                         width=100).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=status_text, font=("Segoe UI", 11, "bold"),
                         text_color=cor_status, width=80).pack(side="left", padx=5, pady=5)
            ctk.CTkLabel(card, text=barbeiro or "---", font=("Segoe UI", 11), text_color=COR_TEXTO_DISCRETO,
                         width=100).pack(side="left", padx=5, pady=5)

            # Ações
            actions = ctk.CTkFrame(card, fg_color="transparent")
            actions.pack(side="right", padx=10)

            if status != "Pago":
                ctk.CTkButton(actions, text="✅ Pagar", width=60, fg_color=COR_VERDE,
                              command=lambda i=p_id: self.marcar_pago(i)).pack(side="left", padx=2)

            ctk.CTkButton(actions, text="🗑️", width=30, fg_color=COR_VERMELHO,
                          command=lambda i=p_id, c=cliente: self.excluir_pendente(i, c)).pack(side="left", padx=2)

    def abrir_novo_pendente(self):
        """Abre modal para novo pendente"""
        modal = ctk.CTkToplevel(self)
        modal.title("Novo Pendente")
        modal.geometry("450x400")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(modal, text="📋 NOVO PENDENTE", font=("Segoe UI", 18, "bold"),
                     text_color=COR_TEXTO).pack(pady=15)

        # Campos
        ctk.CTkLabel(modal, text="Cliente:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_cliente = ctk.CTkEntry(modal, width=350, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_cliente.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Descrição:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_desc = ctk.CTkEntry(modal, width=350, fg_color=COR_CARD, border_color=COR_BORDA,
                                  placeholder_text="Ex: Corte, Barba, etc.")
        entry_desc.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Valor (R$):", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_valor = ctk.CTkEntry(modal, width=150, fg_color=COR_CARD, border_color=COR_BORDA,
                                   placeholder_text="0.00")
        entry_valor.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Data prevista:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_prevista = ctk.CTkEntry(modal, width=150, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_prevista.insert(0, (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d"))
        entry_prevista.pack(pady=5, padx=20)

        def salvar():
            cliente = entry_cliente.get().strip()
            desc = entry_desc.get().strip()
            valor = float(entry_valor.get().replace(",", ".") or 0)
            prevista = entry_prevista.get().strip()

            if not cliente:
                self.show_toast("Informe o nome do cliente!", COR_VERMELHO)
                return
            if not desc:
                self.show_toast("Informe a descrição!", COR_VERMELHO)
                return
            if valor <= 0:
                self.show_toast("Informe um valor válido!", COR_VERMELHO)
                return

            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO pendentes (cliente_nome, descricao, valor, data_pendente, data_prevista, status)
                    VALUES (?, ?, ?, ?, ?, 'Pendente')
                ''', (cliente, desc, valor, datetime.now().strftime("%Y-%m-%d"), prevista))
                conn.commit()
                modal.destroy()
                self.carregar_pendentes()
                self.show_toast("✅ Pendente registrado!", COR_VERDE)
            except Exception as e:
                conn.rollback()
                self.show_toast(f"Erro: {str(e)}", COR_VERMELHO)
            finally:
                conn.close()

        btn_frame = ctk.CTkFrame(modal, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(btn_frame, text="💾 Salvar", fg_color=COR_VERDE, width=120,
                      command=salvar).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Cancelar", fg_color=COR_VERMELHO, width=120,
                      command=modal.destroy).pack(side="left", padx=10)

    def marcar_pago(self, pendente_id):
        """Marca um pendente como pago"""
        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('UPDATE pendentes SET status = "Pago" WHERE id = ?', (pendente_id,))
            conn.commit()
            self.carregar_pendentes()
            self.show_toast("✅ Marcado como pago!", COR_VERDE)
        except Exception as e:
            conn.rollback()
            self.show_toast(f"Erro: {str(e)}", COR_VERMELHO)
        finally:
            conn.close()

    def excluir_pendente(self, pendente_id, cliente):
        """Exclui um pendente"""
        if messagebox.askyesno("Confirmar", f"Excluir pendente de {cliente}?"):
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM pendentes WHERE id = ?', (pendente_id,))
                conn.commit()
                self.carregar_pendentes()
                self.show_toast("🗑️ Removido!", COR_AMARELO)
            except Exception as e:
                conn.rollback()
                self.show_toast(f"Erro: {str(e)}", COR_VERMELHO)
            finally:
                conn.close()

    def show_toast(self, message, color=COR_VERDE):
        if self.after_id:
            self.after_cancel(self.after_id)
        self.toast_label.configure(text=message, fg_color=color)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.after_id = self.after(3000, self.hide_toast)

    def hide_toast(self):
        self.toast_label.place_forget()
        self.after_id = None

    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
