import customtkinter as ctk
from database.sqlite_compat import sqlite3
from database.db_manager import get_connection, register_attendance
from datetime import datetime, timedelta
from tkinter import messagebox
from PIL import Image
import os

from screens.theme import *
from utils.admin_auth import verify_admin_pin


def modal_personalizado(parent, titulo, mensagem, tipo="info", botoes=None):
    modal = ctk.CTkToplevel(parent)
    modal.title(titulo)
    modal.geometry("400x220")
    modal.attributes("-topmost", True)
    modal.grab_set()
    modal.configure(fg_color=COR_FUNDO)

    icone = "!"
    cor_icone = COR_TEXTO
    if tipo == "info":
        icone = "i"
        cor_icone = COR_AZUL
    elif tipo == "aviso":
        icone = "?"
        cor_icone = COR_AMARELO
    elif tipo == "erro":
        icone = "X"
        cor_icone = COR_VERMELHO
    elif tipo == "confirmar":
        icone = "?"
        cor_icone = COR_AMARELO

    header = ctk.CTkFrame(modal, fg_color="transparent")
    header.pack(fill="x", padx=20, pady=(20, 5))
    ctk.CTkLabel(header, text=icone, font=("Segoe UI", 28, "bold"), text_color=cor_icone).pack(side="left", padx=(0, 10))
    ctk.CTkLabel(header, text=titulo, font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO).pack(side="left")

    ctk.CTkLabel(modal, text=mensagem, font=("Segoe UI", 13), text_color=COR_TEXTO_SECUNDARIO, wraplength=350,
                 justify="center").pack(pady=(10, 20))

    btn_frame = ctk.CTkFrame(modal, fg_color="transparent")
    btn_frame.pack(pady=(0, 20))

    if botoes:
        for texto, cor, comando in botoes:
            ctk.CTkButton(
                btn_frame,
                text=texto,
                fg_color=cor,
                hover_color=cor if cor == COR_CINZA_BOTAO else f"{cor}88",
                width=100,
                command=lambda c=comando: (c() if c else modal.destroy())
            ).pack(side="left", padx=5)
    else:
        ctk.CTkButton(
            btn_frame,
            text="OK",
            fg_color=COR_CINZA_BOTAO,
            width=100,
            command=modal.destroy
        ).pack()

    modal.update_idletasks()
    x = (modal.winfo_screenwidth() // 2) - (400 // 2)
    y = (modal.winfo_screenheight() // 2) - (220 // 2)
    modal.geometry(f"+{x}+{y}")

    return modal


class MensalistasScreen(ctk.CTkFrame):
    SCREEN_KEY = "planos"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)

        self.barbeiros = self.carregar_barbeiros()

        self.icons_path = os.path.join(os.path.dirname(__file__), '..', 'icons')
        self.tesoura_verde = None
        self.tesoura_cinza = None

        try:
            tesoura_verde_path = os.path.join(self.icons_path, 'tesouraverde.png')
            if os.path.exists(tesoura_verde_path):
                pil_verde = Image.open(tesoura_verde_path).convert("RGBA")
                self.tesoura_verde = ctk.CTkImage(pil_verde, size=(20, 20))

            tesoura_cinza_path = os.path.join(self.icons_path, 'tesouracinza.png')
            if os.path.exists(tesoura_cinza_path):
                pil_cinza = Image.open(tesoura_cinza_path).convert("RGBA")
                self.tesoura_cinza = ctk.CTkImage(pil_cinza, size=(20, 20))
        except Exception as e:
            print(f"Erro ao carregar icones: {e}")

        top_frame, actions_frame = create_page_header(
            self, "Planos e mensalistas", "Acompanhe contratos, utilizações e vencimentos"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))

        self.btn_atualizar = create_button(
            actions_frame, "Atualizar", self.carregar_mensalistas, width=100
        )
        self.btn_atualizar.pack(side="right", padx=5)

        self.btn_voltar = create_button(
            actions_frame, "Voltar", self.go_back, width=80
        )
        self.btn_voltar.pack(side="right", padx=5)

        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=30, pady=10)

        card1 = create_card(stats_frame)
        card1.pack(side="left", padx=10, fill="x", expand=True)
        ctk.CTkLabel(card1, text="Total de Mensalistas", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=(10, 0))
        self.lbl_total = ctk.CTkLabel(card1, text="0", font=("Segoe UI", 28, "bold"), text_color=COR_TEXTO)
        self.lbl_total.pack(anchor="w", padx=15, pady=(0, 10))

        card2 = create_card(stats_frame)
        card2.pack(side="left", padx=10, fill="x", expand=True)
        ctk.CTkLabel(card2, text="Faturamento Mensal", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=(10, 0))
        self.lbl_faturamento = ctk.CTkLabel(card2, text="R$ 0,00", font=("Segoe UI", 28, "bold"), text_color=COR_VERDE)
        self.lbl_faturamento.pack(anchor="w", padx=15, pady=(0, 10))

        card3 = create_card(stats_frame)
        card3.pack(side="left", padx=10, fill="x", expand=True)
        ctk.CTkLabel(card3, text="Planos a Vencer (7 dias)", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=(10, 0))
        self.lbl_vencer = ctk.CTkLabel(card3, text="0", font=("Segoe UI", 28, "bold"), text_color=COR_AMARELO)
        self.lbl_vencer.pack(anchor="w", padx=15, pady=(0, 10))

        self.lista_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.lista_frame.pack(fill="both", expand=True, padx=30, pady=10)

        self.btn_novo = ctk.CTkButton(
            self,
            text="+ VINCULAR PLANO",
            fg_color=COR_VERDE,
            hover_color=COR_HOVER_VERDE,
            font=("Segoe UI", 14, "bold"),
            width=200,
            height=50,
            corner_radius=25,
            command=self.abrir_cadastro
        )
        self.btn_novo.pack(pady=20)

        self.carregar_mensalistas()

    def carregar_barbeiros(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome FROM barbeiros WHERE ativo=1')
        barbeiros = cursor.fetchall()
        conn.close()
        return barbeiros

    def carregar_mensalistas(self):
        for widget in self.lista_frame.winfo_children():
            widget.destroy()

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                c.id, c.nome, c.telefone,
                p.nome as plano_nome, p.preco,
                cp.usos_restantes, cp.data_vencimento, cp.id as contrato_id,
                cp.data_contratacao
            FROM clientes_planos cp
            JOIN clientes c ON cp.cliente_id = c.id
            JOIN planos p ON cp.plano_id = p.id
            WHERE cp.status = 'Ativo' AND cp.usos_restantes > 0
            ORDER BY cp.data_vencimento ASC
        ''')

        mensalistas = cursor.fetchall()
        historico_por_cliente = {}
        if mensalistas:
            cliente_ids = [row[0] for row in mensalistas]
            placeholders = ",".join("?" for _ in cliente_ids)
            cursor.execute(
                f"""
                SELECT cliente_id, COUNT(*), SUM(valor_cobrado_total), MAX(data)
                FROM atendimentos
                WHERE ativo = 1 AND cliente_id IN ({placeholders})
                GROUP BY cliente_id
                """,
                cliente_ids,
            )
            historico_por_cliente = {
                row[0]: (row[1], row[2], row[3]) for row in cursor.fetchall()
            }
        hoje = datetime.now().date()
        total = len(mensalistas)
        faturamento = sum(m[4] or 0 for m in mensalistas)
        vencendo = sum(
            1
            for m in mensalistas
            if m[6]
            and (datetime.strptime(m[6], "%Y-%m-%d").date() - hoje).days <= 7
        )

        self.lbl_total.configure(text=str(total))
        self.lbl_faturamento.configure(text=f"R$ {faturamento:.2f}")
        self.lbl_vencer.configure(text=str(vencendo))

        if not mensalistas:
            create_empty_state(
                self.lista_frame,
                "Nenhum plano ativo no momento",
                "Os contratos ativos aparecerão aqui após a contratação.",
            ).pack(fill="x", padx=12, pady=24)
            conn.close()
            return

        for row in mensalistas:
            c_id, nome, telefone, plano_nome, preco, usos, vencimento, contrato_id, data_contratacao = row
            data_venc = datetime.strptime(vencimento, '%Y-%m-%d').date()
            dias = (data_venc - hoje).days

            card = create_card(self.lista_frame)
            card.pack(fill="x", pady=5)

            row1 = ctk.CTkFrame(card, fg_color="transparent")
            row1.pack(fill="x", padx=15, pady=(10, 5))

            ctk.CTkLabel(row1, text=nome, font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO).pack(side="left", padx=(0, 15))

            tesouras_frame = ctk.CTkFrame(row1, fg_color="transparent")
            tesouras_frame.pack(side="left", padx=10)

            for i in range(4):
                if i < usos:
                    if self.tesoura_verde:
                        ctk.CTkLabel(tesouras_frame, image=self.tesoura_verde, text="").pack(side="left", padx=1)
                    else:
                        ctk.CTkLabel(tesouras_frame, text="✂️", font=("Segoe UI", 14), text_color=COR_VERDE).pack(side="left", padx=1)
                else:
                    if self.tesoura_cinza:
                        ctk.CTkLabel(tesouras_frame, image=self.tesoura_cinza, text="").pack(side="left", padx=1)
                    else:
                        ctk.CTkLabel(tesouras_frame, text="✂️", font=("Segoe UI", 14), text_color=COR_TEXTO_DISCRETO).pack(side="left", padx=1)

            ctk.CTkLabel(row1, text=f"Telefone: {telefone}", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(side="right")

            row2 = ctk.CTkFrame(card, fg_color="transparent")
            row2.pack(fill="x", padx=15, pady=5)

            ctk.CTkLabel(row2, text=f"Plano: {plano_nome} | R$ {preco:.2f}", font=("Segoe UI", 12), text_color=COR_AMARELO).pack(side="left")

            if dias < 0:
                status_text = f"Vencido ha {abs(dias)} dias"
                status_cor = COR_VERMELHO
            elif dias <= 7:
                status_text = f"Vence em {dias} dias"
                status_cor = COR_AMARELO
            else:
                status_text = f"Vence em {dias} dias"
                status_cor = COR_VERDE

            ctk.CTkLabel(row2, text=status_text, font=("Segoe UI", 12, "bold"), text_color=status_cor).pack(side="left", padx=15)
            ctk.CTkLabel(row2, text=f"Vencimento: {vencimento}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=10)

            row3 = create_card(
                card,
                fg_color=COR_CARD_ELEVADO,
                corner_radius=RAIO_CONTROLE,
                border_width=0,
            )
            row3.pack(fill="x", padx=15, pady=(5, 10))

            total_visitas, total_gasto, ultima_visita = historico_por_cliente.get(
                c_id, (0, 0.0, None)
            )
            total_visitas = total_visitas or 0
            total_gasto = total_gasto or 0.0
            ultima_visita = ultima_visita if ultima_visita else "Nunca"

            info_frame = ctk.CTkFrame(row3, fg_color="transparent")
            info_frame.pack(fill="x", padx=10, pady=5)

            ctk.CTkLabel(info_frame, text=f"Ultima visita: {ultima_visita}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=5)
            ctk.CTkLabel(info_frame, text=f"Total de visitas: {total_visitas}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=15)
            ctk.CTkLabel(info_frame, text=f"Gasto total: R$ {total_gasto:.2f}", font=("Segoe UI", 11, "bold"), text_color=COR_VERDE).pack(side="right", padx=5)

            actions_row = ctk.CTkFrame(card, fg_color="transparent")
            actions_row.pack(fill="x", padx=15, pady=(0, 10))

            if usos > 0:
                ctk.CTkButton(
                    actions_row,
                    text="✂️ Consumir",
                    width=100,
                    fg_color=COR_AZUL,
                    hover_color=COR_HOVER_AZUL,
                    font=("Segoe UI", 12, "bold"),
                    command=lambda i=c_id, n=nome, b=self.barbeiros: self.consumir_uso(i, n, b)
                ).pack(side="left", padx=2)

            if usos <= 1:
                ctk.CTkButton(
                    actions_row,
                    text="Renovar",
                    width=90,
                    fg_color=COR_AMARELO,
                    text_color=COR_PRETO,
                    font=("Segoe UI", 12, "bold"),
                    command=lambda i=c_id, n=nome: self.renovar_plano(i, n)
                ).pack(side="left", padx=2)
            else:
                ctk.CTkLabel(actions_row, text=f"{usos} usos restantes", font=("Segoe UI", 11), text_color=COR_TEXTO_DISCRETO).pack(side="left", padx=10)

            ctk.CTkButton(
                actions_row,
                text="Cancelar",
                width=90,
                fg_color=COR_VERMELHO,
                command=lambda i=contrato_id, n=nome: self.cancelar_plano(i, n)
            ).pack(side="right", padx=2)

            ctk.CTkButton(
                actions_row,
                text="Historico",
                width=90,
                fg_color=COR_AZUL,
                command=lambda i=c_id: self.ver_historico(i)
            ).pack(side="right", padx=2)

        conn.close()

    # ==========================================================
    # FUNÇÃO CACHE PARA SERVIÇO "PLANO"
    # ==========================================================
    def get_servico_plano_id(self):
        """Retorna o ID do serviço 'Plano' (cacheado)"""
        if hasattr(self, '_servico_plano_id') and self._servico_plano_id is not None:
            return self._servico_plano_id
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM servicos WHERE nome = "Plano"')
        result = cursor.fetchone()
        conn.close()
        
        if result:
            self._servico_plano_id = result[0]
        else:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('INSERT INTO servicos (nome, preco_sugerido, ativo) VALUES ("Plano", 0, 1)')
            self._servico_plano_id = cursor.lastrowid
            conn.commit()
            conn.close()
        
        return self._servico_plano_id

    # ==========================================================
    # CONSUMIR USO - COM MODAL MAIOR (500x420)
    # ==========================================================
    def consumir_uso(self, cliente_id, nome_cliente, barbeiros):
        """Consome 1 uso do plano do cliente e registra um atendimento automatico"""
        
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                cp.id as contrato_id, 
                cp.usos_restantes, 
                p.nome as plano_nome, 
                p.preco as plano_preco
            FROM clientes_planos cp
            JOIN planos p ON cp.plano_id = p.id
            WHERE cp.cliente_id = ? AND cp.status = 'Ativo' AND cp.usos_restantes > 0
            ORDER BY cp.data_contratacao DESC
            LIMIT 1
        ''', (cliente_id,))

        plano = cursor.fetchone()
        conn.close()

        if not plano:
            modal_personalizado(
                self,
                "Aviso",
                f"{nome_cliente} não tem um plano ativo com usos disponíveis.",
                "aviso"
            )
            return

        contrato_id, usos_restantes, plano_nome, plano_preco = plano

        # ==========================================================
        # MODAL MAIOR (500x420)
        # ==========================================================
        modal = ctk.CTkToplevel(self)
        modal.title("Consumir Plano")
        modal.geometry("500x420")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        # Frame principal
        main_frame = ctk.CTkFrame(modal, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(main_frame, text="✂️ CONSUMIR PLANO", font=("Segoe UI", 20, "bold"),
                     text_color=COR_TEXTO).pack(pady=(0, 15))

        # ==========================================================
        # INFORMAÇÕES DO CLIENTE (Card)
        # ==========================================================
        info_frame = create_card(main_frame)
        info_frame.pack(fill="x", pady=5)

        info_frame.grid_columnconfigure(0, weight=1)
        info_frame.grid_columnconfigure(1, weight=1)

        # Coluna 1: Cliente
        col1 = ctk.CTkFrame(info_frame, fg_color="transparent")
        col1.grid(row=0, column=0, sticky="nsew", padx=20, pady=15)

        ctk.CTkLabel(col1, text="👤 CLIENTE", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(anchor="w")
        ctk.CTkLabel(col1, text=nome_cliente, font=("Segoe UI", 18, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", pady=(2, 0))

        # Coluna 2: Plano
        col2 = ctk.CTkFrame(info_frame, fg_color="transparent")
        col2.grid(row=0, column=1, sticky="nsew", padx=20, pady=15)

        ctk.CTkLabel(col2, text="📋 PLANO", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(anchor="w")
        ctk.CTkLabel(col2, text=f"{plano_nome}", font=("Segoe UI", 16, "bold"),
                     text_color=COR_AMARELO).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(col2, text=f"R$ {plano_preco:.2f}", font=("Segoe UI", 12),
                     text_color=COR_VERDE).pack(anchor="w")

        # Linha 2: Usos restantes
        info_frame.grid_rowconfigure(1, weight=1)

        col3 = ctk.CTkFrame(info_frame, fg_color="transparent")
        col3.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=20, pady=(0, 15))

        ctk.CTkLabel(col3, text="🎯 USOS RESTANTES", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(anchor="w")
        
        cor_usos = COR_VERDE if usos_restantes > 2 else (COR_AMARELO if usos_restantes > 1 else COR_VERMELHO)
        ctk.CTkLabel(col3, text=str(usos_restantes), font=("Segoe UI", 28, "bold"),
                     text_color=cor_usos).pack(anchor="w")

        # ==========================================================
        # SELECIONAR BARBEIRO
        # ==========================================================
        barbeiro_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        barbeiro_frame.pack(fill="x", pady=(15, 5))

        ctk.CTkLabel(barbeiro_frame, text="✂️ QUEM ATENDEU?", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", pady=(0, 5))

        nomes_barbeiros = [b[1] for b in barbeiros]
        combo_atendente = ctk.CTkOptionMenu(barbeiro_frame, values=nomes_barbeiros,
                                            fg_color=COR_CARD, button_color=COR_CARD,
                                            dropdown_fg_color=COR_CARD,
                                            font=("Segoe UI", 14),
                                            width=300)
        combo_atendente.pack(anchor="w", pady=5)

        # ==========================================================
        # BOTÕES
        # ==========================================================
        btn_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(20, 0))

        confirmado = [False]
        barbeiro_selecionado = [None]

        def confirmar_consumo():
            if not combo_atendente.get():
                modal_personalizado(self, "Erro", "Selecione quem atendeu!", "erro")
                return

            for b_id, b_nome in barbeiros:
                if b_nome == combo_atendente.get():
                    barbeiro_selecionado[0] = b_id
                    break

            if barbeiro_selecionado[0] is None:
                modal_personalizado(self, "Erro", "Barbeiro não encontrado!", "erro")
                return

            confirmado[0] = True
            modal.destroy()

        # Container para botões lado a lado
        botoes_frame = ctk.CTkFrame(btn_frame, fg_color="transparent")
        botoes_frame.pack(fill="x")

        ctk.CTkButton(botoes_frame, text="✅ Confirmar Consumo", fg_color=COR_VERDE,
                      hover_color=COR_HOVER_VERDE, font=("Segoe UI", 15, "bold"),
                      width=220, height=45, corner_radius=10,
                      command=confirmar_consumo).pack(side="left", padx=5)

        ctk.CTkButton(botoes_frame, text="❌ Cancelar", fg_color=COR_VERMELHO,
                      hover_color=COR_HOVER_VERMELHO, font=("Segoe UI", 13, "bold"),
                      width=120, height=45, corner_radius=10,
                      command=modal.destroy).pack(side="left", padx=5)

        # Centraliza a janela
        modal.update_idletasks()
        x = (modal.winfo_screenwidth() // 2) - (500 // 2)
        y = (modal.winfo_screenheight() // 2) - (420 // 2)
        modal.geometry(f"+{x}+{y}")

        self.wait_window(modal)

        if not confirmado[0]:
            return

        # ==========================================================
        # REGISTRA O ATENDIMENTO (OTIMIZADO)
        # ==========================================================
        registro_confirmado = False
        try:
            data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            valor_cobrado = 0.0

            # Busca o serviço "Plano" usando cache
            servico_plano_id = self.get_servico_plano_id()

            success, msg = register_attendance(
                data_atendimento=data,
                atendente_id=barbeiro_selecionado[0],
                cobrador_id=barbeiro_selecionado[0],
                servicos_ids=[servico_plano_id],
                valor_cobrado=valor_cobrado,
                formas_pagamento=[],
                cliente_id=cliente_id,
                observacao="Consumo de plano - Assinatura",
                contrato_plano_id=contrato_id,
            )

            if not success:
                raise Exception(f"Erro ao registrar atendimento: {msg}")

            registro_confirmado = True
            novos_usos = msg["plan_usages_remaining"]

            self.carregar_mensalistas()

            modal_personalizado(
                self,
                "Sucesso",
                f"✅ Atendimento registrado!\n"
                f"Cliente: {nome_cliente}\n"
                f"Serviço: Plano (Assinatura)\n"
                f"Atendente: {combo_atendente.get()}\n"
                f"Usos restantes: {novos_usos}",
                "info"
            )

        except Exception as e:
            modal_personalizado(
                self,
                "Atendimento registrado" if registro_confirmado else "Erro",
                (
                    "O consumo foi salvo, mas a tela não foi atualizada. "
                    "Confira o histórico antes de tentar novamente."
                ) if registro_confirmado else f"Falha ao consumir uso: {str(e)}",
                "info" if registro_confirmado else "erro"
            )

    # ==========================================================
    # CADASTRAR NOVO MENSALISTA - CORRIGIDO (SEM DUPLICAR CLIENTES)
    # ==========================================================
    def abrir_cadastro(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Vincular plano")
        modal.geometry("400x420")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(modal, text="VINCULAR PLANO A CLIENTE", font=("Segoe UI", 18, "bold"), text_color=COR_TEXTO).pack(pady=15)

        ctk.CTkLabel(modal, text="Nome do Cliente:*", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_nome = ctk.CTkEntry(modal, width=320, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_nome.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Telefone (WhatsApp):", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_tel = ctk.CTkEntry(modal, width=320, fg_color=COR_CARD, border_color=COR_BORDA, placeholder_text="(11) 99999-9999 (opcional)")
        entry_tel.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Plano:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, preco FROM planos ORDER BY preco')
        planos = cursor.fetchall()
        conn.close()
        
        opcoes_planos = [f"{p[1]} - R$ {p[2]:.2f}" for p in planos]
        combo_plano = ctk.CTkOptionMenu(modal, values=opcoes_planos, fg_color=COR_CARD, dropdown_fg_color=COR_CARD)
        combo_plano.pack(pady=5, padx=20)
        planos_dict = {f"{p[1]} - R$ {p[2]:.2f}": p[0] for p in planos}

        lbl_status = ctk.CTkLabel(modal, text="", font=("Segoe UI", 11), text_color=COR_AMARELO)
        lbl_status.pack(pady=5)

        def salvar():
            nome = entry_nome.get().strip()
            telefone = entry_tel.get().strip()
            
            if not nome:
                lbl_status.configure(text="⚠️ Nome do cliente é obrigatório!", text_color=COR_VERMELHO)
                return

            plano_selecionado = combo_plano.get()
            if not plano_selecionado:
                lbl_status.configure(text="⚠️ Selecione um plano!", text_color=COR_VERMELHO)
                return

            plano_id = planos_dict[plano_selecionado]

            conn = get_connection()
            cursor = conn.cursor()
            try:
                cliente_id = None
                
                # 1. TENTA BUSCAR POR TELEFONE
                if telefone:
                    telefone_limpo = ''.join(filter(str.isdigit, telefone))
                    cursor.execute(
                        'SELECT id, nome FROM clientes WHERE ativo = 1 AND '
                        'REPLACE(REPLACE(REPLACE(REPLACE(telefone, "(", ""), ")", ""), "-", ""), " ", "") = ?',
                        (telefone_limpo,),
                    )
                    result = cursor.fetchone()
                    if result:
                        cliente_id = result[0]
                        if result[1].lower() != nome.lower():
                            if not messagebox.askyesno("Cliente Existente", 
                                f"O telefone {telefone} pertence a:\n\n"
                                f"👤 {result[1]}\n\n"
                                f"Mas você digitou: {nome}\n\n"
                                f"Deseja usar este cliente?"):
                                cliente_id = None
                
                # 2. SE NÃO ENCONTROU POR TELEFONE, TENTA POR NOME
                if not cliente_id:
                    cursor.execute(
                        "SELECT id FROM clientes WHERE ativo = 1 "
                        "AND nome = ? COLLATE NOCASE",
                        (nome,),
                    )
                    result = cursor.fetchone()
                    if result:
                        cliente_id = result[0]
                        if not messagebox.askyesno("Cliente Existente", 
                            f"Já existe um cliente com o nome: {nome}\n\n"
                            f"Deseja associar o plano a este cliente?"):
                            cliente_id = None
                
                # 3. SE AINDA NÃO ENCONTROU, CRIA NOVO
                if not cliente_id:
                    cursor.execute('INSERT INTO clientes (nome, telefone) VALUES (?, ?)', (nome, telefone if telefone else None))
                    cliente_id = cursor.lastrowid

                # 4. VERIFICA SE JÁ TEM PLANO ATIVO
                cursor.execute('SELECT id FROM clientes_planos WHERE cliente_id = ? AND status = "Ativo"', (cliente_id,))
                if cursor.fetchone():
                    if not messagebox.askyesno("Plano Ativo", 
                        f"Este cliente já tem um plano ativo!\n\n"
                        f"Deseja adicionar um novo plano (o antigo será mantido)?"):
                        conn.close()
                        modal.destroy()
                        return

                # 5. CRIA O NOVO PLANO
                hoje = datetime.now().date()
                vencimento = hoje + timedelta(days=30)
                cursor.execute('''
                    INSERT INTO clientes_planos (cliente_id, plano_id, data_contratacao, data_vencimento, usos_restantes, status)
                    VALUES (?, ?, ?, ?, 4, 'Ativo')
                ''', (cliente_id, plano_id, hoje.isoformat(), vencimento.isoformat()))

                conn.commit()
                
                cursor.execute('SELECT preco FROM planos WHERE id = ?', (plano_id,))
                preco = cursor.fetchone()[0]
                
                modal.destroy()
                self.carregar_mensalistas()
                
                modal_personalizado(
                    self,
                    "Sucesso",
                    f"✅ {nome} contratou o plano de R$ {preco:.2f}!",
                    "info"
                )
                
            except Exception as e:
                conn.rollback()
                lbl_status.configure(text=f"❌ Erro: {str(e)}", text_color=COR_VERMELHO)
            finally:
                conn.close()

        ctk.CTkButton(modal, text="SALVAR", fg_color=COR_VERDE, width=200, height=40, command=salvar).pack(pady=20)

    # ==========================================================
    # RENOVAR PLANO
    # ==========================================================
    def renovar_plano(self, cliente_id, nome_cliente):
        modal = ctk.CTkToplevel(self)
        modal.title(f"Renovar Plano - {nome_cliente}")
        modal.geometry("400x250")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(modal, text="RENOVAR PLANO", font=("Segoe UI", 18, "bold"), text_color=COR_TEXTO).pack(pady=15)
        ctk.CTkLabel(modal, text=f"Cliente: {nome_cliente}", font=("Segoe UI", 14), text_color=COR_TEXTO_SECUNDARIO).pack()
        ctk.CTkLabel(modal, text="Ultimo uso restante!", font=("Segoe UI", 12, "bold"), text_color=COR_AMARELO).pack(pady=5)

        ctk.CTkLabel(modal, text="Selecione o plano:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(pady=10)
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, preco FROM planos ORDER BY preco')
        planos = cursor.fetchall()
        conn.close()
        
        opcoes_planos = [f"{p[1]} - R$ {p[2]:.2f}" for p in planos]
        combo_plano = ctk.CTkOptionMenu(modal, values=opcoes_planos, fg_color=COR_CARD, dropdown_fg_color=COR_CARD)
        combo_plano.pack()
        planos_dict = {f"{p[1]} - R$ {p[2]:.2f}": p[0] for p in planos}

        def confirmar():
            plano_selecionado = combo_plano.get()
            if not plano_selecionado:
                modal_personalizado(self, "Erro", "Selecione um plano!", "erro")
                return
            
            plano_id = planos_dict[plano_selecionado]

            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('UPDATE clientes_planos SET status = "Renovado" WHERE cliente_id = ? AND status = "Ativo"', (cliente_id,))

                hoje = datetime.now().date()
                vencimento = hoje + timedelta(days=30)
                cursor.execute('''
                    INSERT INTO clientes_planos (cliente_id, plano_id, data_contratacao, data_vencimento, usos_restantes, status)
                    VALUES (?, ?, ?, ?, 4, 'Ativo')
                ''', (cliente_id, plano_id, hoje.isoformat(), vencimento.isoformat()))

                conn.commit()
                modal.destroy()
                self.carregar_mensalistas()
                
                cursor.execute('SELECT preco FROM planos WHERE id = ?', (plano_id,))
                preco = cursor.fetchone()[0]
                modal_personalizado(
                    self,
                    "Sucesso",
                    f"Plano renovado para {nome_cliente}!",
                    "info"
                )
            except Exception as e:
                conn.rollback()
                modal_personalizado(
                    self,
                    "Erro",
                    f"Falha ao renovar: {str(e)}",
                    "erro"
                )
            finally:
                conn.close()

        ctk.CTkButton(modal, text="CONFIRMAR", fg_color=COR_VERDE, width=200, height=40, command=confirmar).pack(pady=20)

    # ==========================================================
    # CANCELAR PLANO
    # ==========================================================
    def cancelar_plano(self, contrato_id, nome_cliente):
        modal = ctk.CTkToplevel(self)
        modal.title("Cancelar Plano")
        modal.geometry("300x200")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(modal, text=f"Cancelar plano de {nome_cliente}?", font=("Segoe UI", 14), text_color=COR_TEXTO_SECUNDARIO).pack(pady=20)
        ctk.CTkLabel(modal, text="Digite o PIN do administrador:", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack()
        entry_senha = ctk.CTkEntry(modal, placeholder_text="PIN", show="*", width=200, fg_color=COR_CARD)
        entry_senha.pack(pady=10)

        def confirmar():
            if not verify_admin_pin(entry_senha.get()):
                modal_personalizado(self, "Erro", "PIN incorreto ou não configurado!", "erro")
                return

            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "UPDATE clientes_planos SET status = 'Cancelado' WHERE id = ?",
                    (contrato_id,),
                )
                cursor.execute(
                    "INSERT INTO audit_log "
                    "(evento, entidade, entidade_id, detalhe, criado_em) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        "cancelamento",
                        "plano",
                        contrato_id,
                        f"Plano de {nome_cliente} cancelado.",
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
                conn.commit()
            except sqlite3.Error as error:
                conn.rollback()
                modal_personalizado(self, "Erro", str(error), "erro")
                return
            finally:
                conn.close()

            modal.destroy()
            self.carregar_mensalistas()
            modal_personalizado(
                self,
                "Sucesso",
                f"Plano de {nome_cliente} cancelado!",
                "info"
            )

        ctk.CTkButton(modal, text="CONFIRMAR", fg_color=COR_VERMELHO, width=150, command=confirmar).pack(pady=10)

    # ==========================================================
    # VER HISTORICO
    # ==========================================================
    def ver_historico(self, cliente_id):
        messagebox.showinfo("Historico", f"Historico do cliente ID: {cliente_id}")

    # ==========================================================
    # VOLTAR
    # ==========================================================
    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
