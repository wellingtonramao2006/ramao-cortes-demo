import customtkinter as ctk
from database.db_manager import (
    complete_appointment,
    get_appointment_checkout,
    get_connection,
    get_chave_pix_barbeiro,
    register_attendance,
)
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox
from PIL import Image
import os
from utils.pix_utils import (
    gerar_payload_pix as criar_payload_pix,
    gerar_qrcode_imagem,
)

from screens.theme import *
from utils.user_session import get_current_user


class AtendimentoScreen(ctk.CTkFrame):
    SCREEN_KEY = "atendimento"

    def __init__(self, master, appointment_id=None):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.appointment_id = appointment_id
        self.appointment = (
            get_appointment_checkout(appointment_id)
            if appointment_id is not None
            else None
        )
        self.appointment_service_prices = {}

        self.after_id = None
        self.barbeiros = self.load_barbeiros()
        self.todos_servicos = self.load_servicos()
        
        self.servicos_principais = ["Corte", "Barba", "Sobrancelha"]
        self.outros_servicos = [s for s in self.todos_servicos if s[1] not in self.servicos_principais]

        self.servicos_selecionados_dict = {} 
        self.ultimo_total_sugerido = 0.0 
        self.pagamento_duplo = False
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ==========================================================
        # CABEÇALHO COM LOGO
        # ==========================================================
        logo_img = None
        try:
            logo_path = os.path.join(
                os.path.dirname(__file__), "..", "icons", "ramao.png"
            )
            if os.path.exists(logo_path):
                pil_logo = Image.open(logo_path).convert("RGBA")
                logo_img = ctk.CTkImage(pil_logo, size=(40, 40))
        except (OSError, ValueError):
            pass

        header_frame, header_actions = create_page_header(
            self,
            "Novo atendimento",
            "Serviços, cliente e pagamento",
            image=logo_img,
        )
        header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=30, pady=(10, 0))
        create_button(
            header_actions, "Voltar", self.go_back, width=80
        ).pack(side="right")

        # ==========================================================
        # CORPO (2 colunas)
        # ==========================================================
        main_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=COR_CARD,
            scrollbar_button_hover_color=COR_BORDA,
        )
        main_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=20, pady=10)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)
        main_frame.grid_rowconfigure(0, weight=1)

        # ==========================================================
        # COLUNA ESQUERDA (Dados do Atendimento)
        # ==========================================================
        left_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 15))

        form_frame = create_card(left_frame)
        form_frame.pack(fill="x", pady=5)

        # Data
        data_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
        data_frame.pack(fill="x", padx=15, pady=(10, 5))
        ctk.CTkLabel(data_frame, text="📅 DATA:", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(side="left")
        self.lbl_data = ctk.CTkLabel(data_frame, text=datetime.now().strftime("%d/%m/%Y"), 
                                      font=("Segoe UI", 14), text_color=COR_TEXTO)
        self.lbl_data.pack(side="left", padx=10)

        # Cliente
        ctk.CTkLabel(form_frame, text="👤 CLIENTE (opcional):", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=(5, 2))
        self.entry_cliente = ctk.CTkEntry(form_frame, fg_color=COR_FUNDO, border_color=COR_BORDA,
                                          placeholder_text="Digite o nome do cliente")
        self.entry_cliente.pack(fill="x", padx=15, pady=(0, 10))

        # Barbeiro
        ctk.CTkLabel(form_frame, text="✂️ BARBEIRO:", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=(5, 2))
        
        barbeiro_nomes = [b[1] for b in self.barbeiros]
        self.combo_atendeu = ctk.CTkOptionMenu(form_frame, values=barbeiro_nomes, 
                                               fg_color=COR_FUNDO, button_color=COR_CARD, 
                                               dropdown_fg_color=COR_CARD)
        self.combo_atendeu.pack(fill="x", padx=15, pady=(0, 10))

        # Serviços Rápidos
        ctk.CTkLabel(left_frame, text="⚡ SERVIÇOS RÁPIDOS", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", pady=(15, 5))
        
        services_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        services_frame.pack(fill="x", pady=(0, 10))
        services_frame.grid_columnconfigure(0, weight=1)
        services_frame.grid_columnconfigure(1, weight=1)
        services_frame.grid_columnconfigure(2, weight=1)
        services_frame.grid_rowconfigure(0, weight=1)

        self.id_corte = next((s[0] for s in self.todos_servicos if s[1] == "Corte"), None)
        self.id_barba = next((s[0] for s in self.todos_servicos if s[1] == "Barba"), None)
        self.id_sobrancelha = next((s[0] for s in self.todos_servicos if s[1] == "Sobrancelha"), None)

        self.btn_corte = self.criar_botao_servico(services_frame, "Corte", self.id_corte, 0, 0)
        self.btn_barba = self.criar_botao_servico(services_frame, "Barba", self.id_barba, 0, 1)
        self.btn_sobrancelha = self.criar_botao_servico(services_frame, "Sobrancelha", self.id_sobrancelha, 0, 2)

        # Outros Serviços (dropdown)
        ctk.CTkLabel(left_frame, text="📋 OUTROS SERVIÇOS:", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", pady=(10, 2))
        
        outros_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        outros_frame.pack(fill="x", pady=(0, 10))
        
        nomes_outros = [s[1] for s in self.outros_servicos]
        self.combo_outros = ctk.CTkOptionMenu(
            outros_frame, 
            values=nomes_outros, 
            fg_color=COR_CARD, 
            button_color=COR_CARD, 
            dropdown_fg_color=COR_CARD,
            command=self.selecionar_outros
        )
        self.combo_outros.pack(fill="x")

        # ==========================================================
        # COLUNA DIREITA (Total, Serviços, Pagamento)
        # ==========================================================
        right_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        right_frame.grid(row=0, column=1, sticky="nsew", padx=(15, 0))

        # ==========================================================
        # CARD TOTAL
        # ==========================================================
        total_card = create_card(right_frame)
        total_card.pack(fill="x", pady=5)

        total_header = ctk.CTkFrame(total_card, fg_color="transparent")
        total_header.pack(fill="x", padx=15, pady=(10, 5))

        ctk.CTkLabel(total_header, text="💰 TOTAL A PAGAR", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(side="left")
        
        self.lbl_total_grande = ctk.CTkLabel(total_header, text="R$ 0,00", 
                                              font=("Segoe UI", 32, "bold"),
                                              text_color=COR_VERDE_CLARO)
        self.lbl_total_grande.pack(side="right")

        # ==========================================================
        # PIX (Botão + Chave)
        # ==========================================================
        pix_frame = ctk.CTkFrame(total_card, fg_color="transparent")
        pix_frame.pack(fill="x", padx=15, pady=(0, 10))

        self.btn_gerar_pix = ctk.CTkButton(
            pix_frame, 
            text="💳 GERAR QR CODE PIX", 
            fg_color=COR_AMARELO, 
            text_color=COR_PRETO,
            font=("Segoe UI", 12, "bold"),
            command=self.abrir_popup_pix
        )
        self.btn_gerar_pix.pack(side="left", padx=(0, 10))

        # Label da chave PIX
        self.lbl_chave_pix = ctk.CTkLabel(pix_frame, text="Chave: Carregando...", 
                                          font=("Segoe UI", 10), text_color=COR_TEXTO_DISCRETO)
        self.lbl_chave_pix.pack(side="left")

        # Define o primeiro barbeiro e atualiza a chave
        if barbeiro_nomes:
            self.combo_atendeu.set(barbeiro_nomes[0])
            self.atualizar_chave_pix(barbeiro_nomes[0])
        self.combo_atendeu.configure(command=self.atualizar_chave_pix)

        # ==========================================================
        # SERVIÇOS SELECIONADOS
        # ==========================================================
        ctk.CTkLabel(right_frame, text="📌 SERVIÇOS SELECIONADOS", font=("Segoe UI", 13, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", pady=(10, 5))
        
        self.lista_frame = ctk.CTkScrollableFrame(right_frame, height=100, fg_color=COR_CARD, 
                                                  corner_radius=8, border_width=1, border_color=COR_BORDA)
        self.lista_frame.pack(fill="x", pady=5)
        
        self.lbl_lista_vazia = ctk.CTkLabel(self.lista_frame, text="Nenhum serviço selecionado", 
                                            text_color=COR_TEXTO_DISCRETO, font=("Segoe UI", 12))
        self.lbl_lista_vazia.pack(pady=15)

        # ==========================================================
        # PAGAMENTO
        # ==========================================================
        pagamento_card = create_card(right_frame)
        pagamento_card.pack(fill="x", pady=10)

        ctk.CTkLabel(pagamento_card, text="💳 PAGAMENTO", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", padx=15, pady=(10, 5))
        
        # Linha 1
        pay_row_1 = ctk.CTkFrame(pagamento_card, fg_color="transparent")
        pay_row_1.pack(fill="x", padx=15, pady=5)
        
        ctk.CTkLabel(pay_row_1, text="Forma 1:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11), width=60).pack(side="left")
        self.combo_forma1 = ctk.CTkOptionMenu(pay_row_1, values=["PIX", "Dinheiro", "Débito", "Crédito", "Assinatura"], 
                                              fg_color=COR_FUNDO, button_color=COR_CARD, dropdown_fg_color=COR_CARD, width=110)
        self.combo_forma1.pack(side="left", padx=5)
        
        self.entry_valor_pagar = ctk.CTkEntry(pay_row_1, width=110, fg_color=COR_FUNDO, border_color=COR_BORDA, 
                                              placeholder_text="Valor")
        self.entry_valor_pagar.pack(side="left", padx=5)
        self.entry_valor_pagar.bind("<KeyRelease>", self.check_payment)

        self.btn_add_payment = ctk.CTkButton(pay_row_1, text="+", width=30, fg_color=COR_CINZA, 
                                             hover_color=COR_TEXTO_DISCRETO, command=self.toggle_segundo_pagamento)
        self.btn_add_payment.pack(side="left", padx=5)

        # Linha 2 (opcional)
        self.pay_row_2 = ctk.CTkFrame(pagamento_card, fg_color="transparent")
        self.pay_row_2.pack(fill="x", padx=15, pady=5)
        self.pay_row_2.pack_forget()
        
        ctk.CTkLabel(self.pay_row_2, text="Forma 2:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11), width=60).pack(side="left")
        self.combo_forma2 = ctk.CTkOptionMenu(self.pay_row_2, values=["PIX", "Dinheiro", "Débito", "Crédito"], 
                                              fg_color=COR_FUNDO, button_color=COR_CARD, dropdown_fg_color=COR_CARD, width=110)
        self.combo_forma2.set("PIX")
        self.combo_forma2.pack(side="left", padx=5)
        
        self.entry_valor2 = ctk.CTkEntry(self.pay_row_2, width=110, fg_color=COR_FUNDO, border_color=COR_BORDA, 
                                         placeholder_text="Valor")
        self.entry_valor2.pack(side="left", padx=5)
        self.entry_valor2.bind("<KeyRelease>", self.check_payment)

        # Status
        self.label_status = ctk.CTkLabel(pagamento_card, text="Aguardando dados...", 
                                         text_color=COR_TEXTO_TERCIARIO, font=("Segoe UI", 11))
        self.label_status.pack(anchor="w", padx=15, pady=5)

        # ==========================================================
        # BOTÕES (Voltar + Registrar + Pendente)
        # ==========================================================
        btn_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(10, 0))
        
        # Voltar (esquerda)
        ctk.CTkButton(btn_frame, text="Voltar", fg_color=COR_CINZA_BOTAO, width=80, 
                      command=self.go_back).pack(side="left", padx=5)
        
        # Container para os botões da direita
        right_btns = ctk.CTkFrame(btn_frame, fg_color="transparent")
        right_btns.pack(side="right")
        
        # Botão Pendente (discreto)
        self.btn_pendente = ctk.CTkButton(
            right_btns, 
            text="⏳ Pendente", 
            fg_color="transparent", 
            hover_color=COR_LARANJA,
            text_color=COR_TEXTO_DISCRETO,
            font=("Segoe UI", 11),
            width=80,
            height=35,
            command=self.salvar_como_pendente
        )
        self.btn_pendente.pack(side="left", padx=5)
        self.btn_pendente.configure(state="disabled")
        
        # Botão Registrar (verde)
        self.btn_register = ctk.CTkButton(
            right_btns, 
            text="✅ Registrar", 
            fg_color=COR_VERDE, 
            hover_color=COR_HOVER_VERDE,
            font=("Segoe UI", 14, "bold"),
            height=40,
            width=160,
            command=self.register_attendance
        )
        self.btn_register.configure(state="disabled")
        self.btn_register.pack(side="left")

        # Toast
        self.toast_label = ctk.CTkLabel(self, text="", fg_color=COR_CARD, corner_radius=10, 
                                        padx=20, pady=10, border_width=1, border_color=COR_BORDA)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.toast_label.place_forget()

        # ==========================================================
        # VARIÁVEIS
        # ==========================================================
        self.chave_pix_atual = None
        self.qr_code_img = None
        self.ultimo_cliente_nome = None
        self.ultimo_barbeiro_nome = None
        self.ultimo_valor = 0.0
        if self.appointment:
            self._prefill_appointment()

    def _prefill_appointment(self):
        appointment = self.appointment
        self.appointment_service_prices = {
            service_id: price
            for service_id, _name, price, _duration in appointment["servicos"]
        }
        self.entry_cliente.insert(0, appointment["cliente"])
        self.entry_cliente.configure(state="disabled")
        self.combo_atendeu.set(appointment["barbeiro"])
        self.combo_atendeu.configure(state="disabled")
        self.atualizar_chave_pix(appointment["barbeiro"])
        for service_id, _name, _price, _duration in appointment["servicos"]:
            self.servicos_selecionados_dict[service_id] = (
                self.servicos_selecionados_dict.get(service_id, 0) + 1
            )
        self.update_total()
        booked_total = sum(service[2] for service in appointment["servicos"])
        self.entry_valor_pagar.delete(0, "end")
        self.entry_valor_pagar.insert(0, f"{booked_total:.2f}")
        self.atualizar_lista_servicos()
        self.atualizar_botoes()
        for button in (self.btn_corte, self.btn_barba, self.btn_sobrancelha):
            if button is not None:
                button.configure(state="disabled")
        self.combo_outros.configure(state="disabled")
        self.btn_pendente.configure(state="disabled")
        self.btn_register.configure(text="Concluir e receber")

    def criar_botao_servico(self, parent, nome, id_servico, row, col):
        btn = ctk.CTkButton(parent, text=nome, fg_color=COR_CARD, hover_color=COR_VERMELHO,
                            corner_radius=8, border_width=1, border_color=COR_BORDA, height=50,
                            font=("Segoe UI", 13, "bold"),
                            command=lambda: self.adicionar_servico_principal(nome, id_servico))
        btn.bind("<Button-3>", lambda e, i=id_servico: self.remover_servico_principal(i))
        btn.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        return btn

    def adicionar_servico_principal(self, nome, id_servico):
        if id_servico in self.servicos_selecionados_dict:
            self.servicos_selecionados_dict[id_servico] += 1
        else:
            self.servicos_selecionados_dict[id_servico] = 1
        self.update_total()
        self.atualizar_lista_servicos()
        self.atualizar_botoes()

    def remover_servico_principal(self, id_servico):
        if id_servico in self.servicos_selecionados_dict:
            if self.servicos_selecionados_dict[id_servico] > 1:
                self.servicos_selecionados_dict[id_servico] -= 1
            else:
                del self.servicos_selecionados_dict[id_servico]
            self.update_total()
            self.atualizar_lista_servicos()
            self.atualizar_botoes()

    def selecionar_outros(self, choice):
        if choice:
            servico = next((s for s in self.outros_servicos if s[1] == choice), None)
            if servico:
                s_id = servico[0]
                if s_id in self.servicos_selecionados_dict:
                    self.servicos_selecionados_dict[s_id] += 1
                else:
                    self.servicos_selecionados_dict[s_id] = 1
        self.update_total()
        self.atualizar_lista_servicos()
        self.atualizar_botoes()

    def atualizar_lista_servicos(self):
        for widget in self.lista_frame.winfo_children(): widget.destroy()
        if not self.servicos_selecionados_dict:
            self.lbl_lista_vazia = ctk.CTkLabel(self.lista_frame, text="Nenhum serviço selecionado", 
                                                text_color=COR_TEXTO_DISCRETO, font=("Segoe UI", 12))
            self.lbl_lista_vazia.pack(pady=15)
            return

        for s_id, qtd in self.servicos_selecionados_dict.items():
            s_data = next((s for s in self.todos_servicos if s[0] == s_id), None)
            if s_data:
                nome = s_data[1]
                preco_unit = self.appointment_service_prices.get(s_id, s_data[2])
                total_item = preco_unit * qtd
                
                row = create_card(
                    self.lista_frame,
                    fg_color=COR_CARD_ELEVADO,
                    corner_radius=RAIO_CONTROLE,
                    border_width=0,
                )
                row.pack(fill="x", pady=2)
                
                if qtd > 1:
                    nome_exibicao = f"{nome} x{qtd}"
                else:
                    nome_exibicao = nome
                    
                ctk.CTkLabel(row, text=nome_exibicao, font=("Segoe UI", 12),
                             text_color=COR_TEXTO, anchor="w").pack(side="left", padx=10, pady=5, expand=True, fill="x")
                
                ctk.CTkLabel(row, text=f"R$ {total_item:.2f}", font=("Segoe UI", 14, "bold"),
                             text_color=COR_VERDE_CLARO, anchor="e").pack(side="left", padx=5)
                
                if self.appointment_id is None:
                    btn_remover = ctk.CTkButton(
                        row,
                        text="✕",
                        width=20,
                        height=20,
                        fg_color="transparent",
                        hover_color=COR_VERMELHO,
                        text_color=COR_TEXTO_FRACO,
                        corner_radius=10,
                        font=("Segoe UI", 10),
                        command=lambda i=s_id: self.remover_servico_principal(i),
                    )
                    btn_remover.pack(side="right", padx=8)

    def toggle_segundo_pagamento(self):
        if self.pagamento_duplo:
            self.pay_row_2.pack_forget()
            self.btn_add_payment.configure(text="+")
            self.pagamento_duplo = False
        else:
            self.pay_row_2.pack(fill="x", padx=15, pady=5)
            self.btn_add_payment.configure(text="−")
            self.pagamento_duplo = True
        self.check_payment()

    def show_toast(self, message, color=COR_VERDE):
        if self.after_id: self.after_cancel(self.after_id)
        self.toast_label.configure(text=message, fg_color=color)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.after_id = self.after(3000, self.hide_toast)

    def hide_toast(self):
        self.toast_label.place_forget()
        self.after_id = None

    def load_barbeiros(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome FROM barbeiros WHERE ativo=1')
        res = cursor.fetchall()
        conn.close()
        user = get_current_user()
        if user.role == "barbeiro":
            res = [barber for barber in res if barber[0] == user.barber_id]
        return res

    def load_servicos(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, preco_sugerido FROM servicos WHERE ativo=1')
        res = cursor.fetchall()
        conn.close()
        return res

    def update_total(self):
        total = 0.0
        for s_id, qtd in self.servicos_selecionados_dict.items():
            s_data = next((s for s in self.todos_servicos if s[0] == s_id), None)
            if s_data:
                total += self.appointment_service_prices.get(s_id, s_data[2]) * qtd
        self.lbl_total_grande.configure(text=f"R$ {total:.2f}")
        current_value = self.entry_valor_pagar.get().replace(",", ".")
        try:
            manual_val = float(current_value)
        except:
            manual_val = 0.0
        if self.entry_valor_pagar.get() == "" or abs(manual_val - self.ultimo_total_sugerido) < 0.01:
            self.entry_valor_pagar.delete(0, 'end')
            self.entry_valor_pagar.insert(0, f"{total:.2f}")
        self.ultimo_total_sugerido = total
        self.ultimo_valor = total
        self.check_payment()

    def check_payment(self, event=None):
        try:
            cobrado = float(self.entry_valor_pagar.get().replace(",", "."))
            self.ultimo_valor = cobrado
            if self.pagamento_duplo:
                v2 = float(self.entry_valor2.get().replace(",", ".") or 0)
                if v2 > cobrado:
                    self.label_status.configure(text="Forma 2 não pode ser maior que o Total", 
                                                text_color=COR_VERMELHO)
                    self.btn_register.configure(state="disabled")
                    self.btn_pendente.configure(state="disabled")
                    return
                else:
                    self.label_status.configure(text="OK! Pagamento dividido.", text_color=COR_VERDE_CLARO)
                    self.btn_register.configure(state="normal")
                    self.btn_pendente.configure(state="normal")
            else:
                if cobrado > 0:
                    self.label_status.configure(text="OK!", text_color=COR_VERDE_CLARO)
                    self.btn_register.configure(state="normal")
                    self.btn_pendente.configure(state="normal")
                else:
                    self.label_status.configure(text="Digite o valor a pagar", text_color=COR_AMARELO)
                    self.btn_register.configure(state="disabled")
                    self.btn_pendente.configure(state="disabled")
        except ValueError:
            self.label_status.configure(text="Valor inválido", text_color=COR_VERMELHO)
            self.btn_register.configure(state="disabled")
            self.btn_pendente.configure(state="disabled")

    def atualizar_botoes(self):
        """Atualiza o estado dos botões baseado no formulário"""
        if self.servicos_selecionados_dict:
            try:
                valor = float(self.entry_valor_pagar.get().replace(",", "."))
                if valor > 0:
                    self.btn_pendente.configure(state="normal")
                    self.btn_register.configure(state="normal")
                    return
            except:
                pass
        self.btn_pendente.configure(state="disabled")
        self.btn_register.configure(state="disabled")

    def gerar_payload_pix(self, chave, nome, valor, cidade="FRANCO DA ROCHA"):
        return criar_payload_pix(chave, valor, nome, cidade)

    # ==========================================================
    # FUNÇÕES PIX
    # ==========================================================
    def atualizar_chave_pix(self, barbeiro_nome):
        if not barbeiro_nome:
            self.lbl_chave_pix.configure(text="Chave: Selecione um barbeiro", text_color=COR_TEXTO_DISCRETO)
            self.chave_pix_atual = None
            return
            
        for b_id, b_nome in self.barbeiros:
            if b_nome == barbeiro_nome:
                self.chave_pix_atual = get_chave_pix_barbeiro(b_id)
                if self.chave_pix_atual:
                    self.lbl_chave_pix.configure(text=f"Chave: {self.chave_pix_atual}", 
                                                  text_color=COR_VERDE_CLARO)
                else:
                    self.lbl_chave_pix.configure(text="Chave: Barbeiro sem PIX", 
                                                  text_color=COR_TEXTO_DISCRETO)
                break

    def abrir_popup_pix(self):
        if not self.servicos_selecionados_dict:
            self.show_toast("Selecione pelo menos um serviço primeiro!", COR_VERMELHO)
            return
        
        barbeiro_atual = self.combo_atendeu.get()
        if not barbeiro_atual:
            self.show_toast("Selecione um barbeiro!", COR_VERMELHO)
            return
            
        self.atualizar_chave_pix(barbeiro_atual)
        
        if not self.chave_pix_atual:
            self.show_toast("Barbeiro sem chave PIX cadastrada!", COR_VERMELHO)
            return
        
        try:
            valor = float(self.entry_valor_pagar.get().replace(",", "."))
            if valor <= 0:
                self.show_toast("O valor deve ser maior que zero!", COR_VERMELHO)
                return
        except:
            self.show_toast("Valor inválido!", COR_VERMELHO)
            return

        chave = self.chave_pix_atual
        nome = self.combo_atendeu.get()
        cidade = "FRANCO DA ROCHA"
        
        # ==========================================================
        # GERAR PAYLOAD
        # ==========================================================
        payload_final = criar_payload_pix(chave, valor, nome, cidade)
        
        # ==========================================================
        # GERAR QR CODE
        # ==========================================================
        pil_img = gerar_qrcode_imagem(payload_final).resize((250, 250))
        qr_img = ctk.CTkImage(pil_img, size=(220, 220))
        
        # ==========================================================
        # MOSTRAR POPUP
        # ==========================================================
        popup = ctk.CTkToplevel(self)
        popup.title("QR Code PIX")
        popup.geometry("350x450")
        popup.attributes("-topmost", True)
        popup.grab_set()
        popup.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(popup, text="💳 PAGAMENTO PIX", font=("Segoe UI", 18, "bold"),
                     text_color=COR_AMARELO).pack(pady=(15, 5))
        ctk.CTkLabel(popup, text=f"Valor: R$ {valor:.2f}", font=("Segoe UI", 20, "bold"),
                     text_color=COR_VERDE_CLARO).pack(pady=5)

        qr_label = ctk.CTkLabel(popup, image=qr_img, text="")
        qr_label.pack(pady=10)

        ctk.CTkLabel(popup, text=f"Chave: {chave}", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack(pady=5)

        def copiar_chave():
            popup.clipboard_clear()
            popup.clipboard_append(chave)
            self.show_toast("✅ Chave PIX copiada!", COR_VERDE)

        ctk.CTkButton(popup, text="📋 Copiar Chave PIX", fg_color=COR_CINZA, hover_color=COR_TEXTO_DISCRETO,
                      width=150, command=copiar_chave).pack(pady=10)
        ctk.CTkButton(popup, text="Fechar", fg_color=COR_VERMELHO, hover_color=COR_HOVER_VERMELHO,
                      width=150, command=popup.destroy).pack(pady=10)

    # ==========================================================
    # SALVAR COMO PENDENTE
    # ==========================================================
    def salvar_como_pendente(self):
        if not self.servicos_selecionados_dict:
            self.show_toast("Selecione pelo menos um serviço!", COR_VERMELHO)
            return

        cliente_nome = self.entry_cliente.get().strip()
        if not cliente_nome:
            self.show_toast("Informe o nome do cliente!", COR_VERMELHO)
            return

        barbeiro_nome = self.combo_atendeu.get()
        valor = float(self.entry_valor_pagar.get().replace(",", "."))
        if valor <= 0:
            self.show_toast("Informe um valor válido!", COR_VERMELHO)
            return

        self.abrir_pendente_rapido(valor, cliente_nome, barbeiro_nome)

    def abrir_pendente_rapido(self, valor, cliente_nome, barbeiro_nome):
        modal = ctk.CTkToplevel(self)
        modal.title("Registrar Pendente")
        modal.geometry("400x380")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        ctk.CTkLabel(modal, text="📋 REGISTRAR PENDENTE", font=("Segoe UI", 18, "bold"),
                     text_color=COR_TEXTO).pack(pady=15)

        ctk.CTkLabel(modal, text="Cliente:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_cliente = ctk.CTkEntry(modal, width=320, fg_color=COR_CARD, border_color=COR_BORDA)
        if cliente_nome:
            entry_cliente.insert(0, cliente_nome)
        entry_cliente.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Descrição:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_desc = ctk.CTkEntry(modal, width=320, fg_color=COR_CARD, border_color=COR_BORDA)
        servicos_texto = []
        for s_id, qtd in self.servicos_selecionados_dict.items():
            s_data = next((s for s in self.todos_servicos if s[0] == s_id), None)
            if s_data:
                if qtd > 1:
                    servicos_texto.append(f"{s_data[1]} x{qtd}")
                else:
                    servicos_texto.append(s_data[1])
        entry_desc.insert(0, ", ".join(servicos_texto))
        entry_desc.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Valor (R$):", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_valor = ctk.CTkEntry(modal, width=150, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_valor.insert(0, f"{valor:.2f}")
        entry_valor.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Data prevista (DD/MM/AAAA):", font=("Segoe UI", 12),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        entry_prevista = ctk.CTkEntry(modal, width=150, fg_color=COR_CARD, border_color=COR_BORDA,
                                      placeholder_text="DD/MM/AAAA")
        entry_prevista.insert(0, (datetime.now() + timedelta(days=7)).strftime("%d/%m/%Y"))
        entry_prevista.pack(pady=5, padx=20)

        ctk.CTkLabel(modal, text="Barbeiro:", font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        barbeiro_nomes = [b[1] for b in self.barbeiros]
        combo_barbeiro = ctk.CTkOptionMenu(modal, values=barbeiro_nomes,
                                            fg_color=COR_CARD, button_color=COR_CARD,
                                            dropdown_fg_color=COR_CARD)
        if barbeiro_nome:
            combo_barbeiro.set(barbeiro_nome)
        else:
            combo_barbeiro.set(barbeiro_nomes[0] if barbeiro_nomes else "")
        combo_barbeiro.pack(pady=5, padx=20)

        def salvar_pendente():
            cliente = entry_cliente.get().strip()
            desc = entry_desc.get().strip()
            try:
                valor_pendente = float(entry_valor.get().replace(",", ".") or 0)
            except:
                self.show_toast("Valor inválido!", COR_VERMELHO)
                return
            prevista = entry_prevista.get().strip()

            if not cliente:
                self.show_toast("Informe o nome do cliente!", COR_VERMELHO)
                return
            if not desc:
                self.show_toast("Informe a descrição!", COR_VERMELHO)
                return
            if valor_pendente <= 0:
                self.show_toast("Informe um valor válido!", COR_VERMELHO)
                return

            try:
                data_obj = datetime.strptime(prevista, "%d/%m/%Y")
                prevista_formatada = data_obj.strftime("%Y-%m-%d")
            except:
                self.show_toast("Data inválida! Use DD/MM/AAAA", COR_VERMELHO)
                return

            barbeiro_selecionado = combo_barbeiro.get()
            barbeiro_id = None
            for b_id, b_nome in self.barbeiros:
                if b_nome == barbeiro_selecionado:
                    barbeiro_id = b_id
                    break

            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO pendentes (cliente_nome, descricao, valor, data_pendente, data_prevista, status, barbeiro_id)
                    VALUES (?, ?, ?, ?, ?, 'Pendente', ?)
                ''', (cliente, desc, valor_pendente, datetime.now().strftime("%Y-%m-%d"), prevista_formatada, barbeiro_id))
                conn.commit()
                modal.destroy()
                self.show_toast("✅ Pendente registrado!", COR_VERDE)
                self.clear_form()
            except Exception as e:
                conn.rollback()
                self.show_toast(f"Erro: {str(e)}", COR_VERMELHO)
            finally:
                conn.close()

        btn_frame = ctk.CTkFrame(modal, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(btn_frame, text="💾 Salvar Pendente", fg_color=COR_LARANJA, text_color=COR_PRETO,
                      width=150, command=salvar_pendente).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Cancelar", fg_color=COR_VERMELHO, width=120,
                      command=modal.destroy).pack(side="left", padx=10)

    def register_attendance(self):
        if not self.servicos_selecionados_dict:
            self.show_toast("Selecione pelo menos um serviço.", COR_VERMELHO)
            return

        barbeiro_nome_atendeu = self.combo_atendeu.get()
        id_atendeu = next(b[0] for b in self.barbeiros if b[1] == barbeiro_nome_atendeu)
        
        data = datetime.now().strftime("%Y-%m-%d")
        valor_cobrado = float(self.entry_valor_pagar.get().replace(",", "."))

        formas = []
        f1 = self.combo_forma1.get()
        if valor_cobrado > 0:
            formas.append((f1, valor_cobrado))
        if self.pagamento_duplo:
            v2 = float(self.entry_valor2.get().replace(",", ".") or 0)
            if v2 > 0:
                f2 = self.combo_forma2.get()
                formas = [(f1, valor_cobrado - v2), (f2, v2)]

        ids_expandidos = []
        for s_id, qtd in self.servicos_selecionados_dict.items():
            for _ in range(qtd):
                ids_expandidos.append(s_id)

        cliente_nome = self.entry_cliente.get().strip()
        cliente_id = None
        if cliente_nome:
            conn = None
            try:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id FROM clientes WHERE ativo = 1 AND nome = ? COLLATE NOCASE",
                    (cliente_nome,),
                )
                result = cursor.fetchone()
                if result:
                    cliente_id = result[0]
                else:
                    cursor.execute('INSERT INTO clientes (nome) VALUES (?)', (cliente_nome,))
                    cliente_id = cursor.lastrowid
                conn.commit()
            except Exception as e:
                self.show_toast(f"Erro ao buscar/criar cliente: {str(e)}", COR_VERMELHO)
                return
            finally:
                if conn:
                    conn.close()

        if self.appointment_id is not None:
            try:
                result = complete_appointment(
                    self.appointment_id, valor_cobrado, formas
                )
                self.appointment_id = None
                self.appointment = None
                self.appointment_service_prices.clear()
                self.btn_register.configure(text="✅ Registrar")
                self.entry_cliente.configure(state="normal")
                self.combo_atendeu.configure(
                    state="disabled" if get_current_user().role == "barbeiro" else "normal"
                )
                self.show_toast(
                    f"✅ Agendamento concluído e atendimento #{result['attendance_id']} registrado!",
                    COR_VERDE,
                )
                self.clear_form()
            except (ValueError, PermissionError, RuntimeError) as error:
                self.show_toast(f"❌ Erro: {error}", COR_VERMELHO)
            return

        success, result = register_attendance(data, id_atendeu, id_atendeu, ids_expandidos, valor_cobrado, formas, cliente_id)

        if success:
            self.show_toast(f"✅ Atendimento #{result['attendance_id']} registrado!", COR_VERDE)
            self.clear_form()
        else:
            self.show_toast(f"❌ Erro: {result}", COR_VERMELHO)

    def clear_form(self):
        self.servicos_selecionados_dict = {}
        self.ultimo_total_sugerido = 0.0
        self.entry_valor_pagar.delete(0, 'end')
        self.entry_valor_pagar.insert(0, "0.00")
        if self.pagamento_duplo:
            self.toggle_segundo_pagamento()
        self.entry_valor2.delete(0, 'end')
        self.combo_forma1.set("PIX")
        self.combo_forma2.set("PIX")
        self.entry_cliente.delete(0, 'end')
        self.update_total()
        self.atualizar_lista_servicos()
        self.label_status.configure(text="Aguardando dados...", text_color=COR_TEXTO_TERCIARIO)
        self.btn_register.configure(state="disabled")
        self.btn_pendente.configure(state="disabled")
        
        barbeiro_atual = self.combo_atendeu.get()
        if barbeiro_atual:
            self.atualizar_chave_pix(barbeiro_atual)

    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
