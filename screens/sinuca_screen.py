import customtkinter as ctk
from database.db_manager import (
    registrar_venda_fichas, anular_venda_fichas, listar_fichas,
    calcular_faturamento_sinuca, get_config
)
from datetime import datetime
from database.sqlite_compat import sqlite3

from screens.theme import *
from utils.admin_auth import verify_admin_pin


class SinucaScreen(ctk.CTkFrame):
    SCREEN_KEY = "sinuca"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.after_id = None

        # ==========================================================
        # TOPO
        # ==========================================================
        top_frame, header_actions = create_page_header(
            self, "Mesa de sinuca", "Vendas de fichas e participação da mesa"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))

        create_button(
            header_actions, "Voltar", self.go_back, width=80
        ).pack(side="right")

        # ==========================================================
        # FORMULÁRIO DE VENDA
        # ==========================================================
        form_frame = create_card(self)
        form_frame.pack(fill="x", padx=30, pady=10)

        ctk.CTkLabel(form_frame, text="REGISTRAR VENDA DE FICHAS", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", padx=15, pady=(15, 10))

        row1 = ctk.CTkFrame(form_frame, fg_color="transparent")
        row1.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(row1, text="Data:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=(0, 5))
        self.entry_data = ctk.CTkEntry(row1, width=110, fg_color=COR_FUNDO, border_color=COR_BORDA)
        self.entry_data.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_data.pack(side="left", padx=5)

        ctk.CTkLabel(row1, text="Qtd. Fichas:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=(15, 5))
        self.entry_qtd = ctk.CTkEntry(row1, width=80, fg_color=COR_FUNDO, border_color=COR_BORDA, placeholder_text="1")
        self.entry_qtd.pack(side="left", padx=5)

        ctk.CTkLabel(row1, text="Valor/Ficha (R$):", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=(15, 5))
        self.entry_valor = ctk.CTkEntry(row1, width=90, fg_color=COR_FUNDO, border_color=COR_BORDA, placeholder_text="5.00")
        self.entry_valor.pack(side="left", padx=5)

        ctk.CTkLabel(row1, text="Forma:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=(15, 5))
        self.combo_forma = ctk.CTkOptionMenu(row1, values=["Dinheiro", "PIX", "Débito", "Crédito"],
                                             fg_color=COR_FUNDO, button_color=COR_FUNDO, dropdown_fg_color=COR_FUNDO, width=110)
        self.combo_forma.pack(side="left", padx=5)

        ctk.CTkButton(row1, text="Registrar", fg_color=COR_VERDE, hover_color=COR_HOVER_VERDE,
                      width=100, command=self.registrar).pack(side="left", padx=(15, 0))

        # ==========================================================
        # CARDS DE TOTAIS
        # ==========================================================
        self.totais_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.totais_frame.pack(fill="x", padx=30, pady=10)
        self.totais_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.card_bruto = self._criar_card(self.totais_frame, "Faturamento Bruto", 0)
        self.card_repasse = self._criar_card(self.totais_frame, "Repasse Dono da Mesa", 1)
        self.card_liquido = self._criar_card(self.totais_frame, "Líquido da Barbearia", 2)

        # ==========================================================
        # FILTRO DE PERÍODO
        # ==========================================================
        filtro_frame = ctk.CTkFrame(self, fg_color="transparent")
        filtro_frame.pack(fill="x", padx=30, pady=(5, 0))

        ctk.CTkLabel(filtro_frame, text="Início:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        self.entry_inicio = ctk.CTkEntry(filtro_frame, width=110, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_inicio.insert(0, datetime.now().replace(day=1).strftime("%Y-%m-%d"))
        self.entry_inicio.pack(side="left", padx=5)

        ctk.CTkLabel(filtro_frame, text="Fim:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        self.entry_fim = ctk.CTkEntry(filtro_frame, width=110, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_fim.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_fim.pack(side="left", padx=5)

        ctk.CTkButton(filtro_frame, text="Filtrar", fg_color=COR_VERMELHO, hover_color=COR_HOVER_VERMELHO,
                      width=80, command=self.carregar_dados).pack(side="left", padx=5)

        percentual_atual = get_config('percentual_sinuca', '0')
        ctk.CTkLabel(filtro_frame, text=f"Repasse configurado: {percentual_atual}%",
                     text_color=COR_TEXTO_DISCRETO, font=("Segoe UI", 11)).pack(side="right", padx=10)

        # ==========================================================
        # LISTA DE VENDAS
        # ==========================================================
        self.lista_frame = ctk.CTkScrollableFrame(self, fg_color=COR_CARD, corner_radius=12,
                                                   border_width=1, border_color=COR_BORDA)
        self.lista_frame.pack(fill="both", expand=True, padx=30, pady=15)

        self.toast_label = ctk.CTkLabel(self, text="", fg_color=COR_CARD, corner_radius=10,
                                        padx=20, pady=10, border_width=1, border_color=COR_BORDA)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.toast_label.place_forget()

        self.carregar_dados()

    def _criar_card(self, parent, titulo, coluna):
        card = create_card(parent)
        card.grid(row=0, column=coluna, sticky="nsew", padx=5)
        ctk.CTkLabel(card, text=titulo, font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(pady=(12, 0))
        valor_lbl = ctk.CTkLabel(card, text="R$ 0,00", font=("Segoe UI", 20, "bold"), text_color=COR_TEXTO)
        valor_lbl.pack(pady=(0, 12))
        return valor_lbl

    # ==========================================================
    # AÇÕES
    # ==========================================================
    def registrar(self):
        data = self.entry_data.get().strip()
        try:
            qtd = int(self.entry_qtd.get() or "0")
            valor = float(self.entry_valor.get().replace(",", ".") or "0")
        except ValueError:
            self.show_toast("Quantidade e valor precisam ser números válidos.", COR_VERMELHO)
            return

        if qtd <= 0 or valor <= 0:
            self.show_toast("Informe quantidade e valor maiores que zero.", COR_VERMELHO)
            return

        forma = self.combo_forma.get()
        success, msg = registrar_venda_fichas(data, qtd, valor, forma)

        if success:
            self.show_toast("Venda de fichas registrada!", COR_VERDE)
            self.entry_qtd.delete(0, 'end')
            self.entry_valor.delete(0, 'end')
            self.carregar_dados()
        else:
            self.show_toast(f"Erro: {msg}", COR_VERMELHO)

    def excluir(self, ficha_id):
        modal = ctk.CTkToplevel(self)
        modal.title("Anular venda de fichas")
        modal.geometry("360x300")
        modal.transient(self.winfo_toplevel())
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        ctk.CTkLabel(
            modal,
            text="Anular esta venda? O registro será preservado.",
            text_color=COR_TEXTO,
        ).pack(pady=(18, 8))
        ctk.CTkLabel(modal, text="Motivo da anulação", text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20)
        reason = ctk.CTkTextbox(modal, height=70)
        reason.pack(fill="x", padx=20, pady=8)
        pin = ctk.CTkEntry(modal, show="*", placeholder_text="PIN do administrador")
        pin.pack(fill="x", padx=20, pady=8)

        def confirm():
            if not verify_admin_pin(pin.get()):
                self.show_toast(
                    "PIN incorreto ou não configurado em Configurações.",
                    COR_VERMELHO,
                )
                return
            try:
                anular_venda_fichas(
                    ficha_id, reason.get("1.0", "end").strip()
                )
            except (ValueError, sqlite3.Error) as error:
                self.show_toast(str(error), COR_VERMELHO)
                return
            modal.destroy()
            self.show_toast("Venda anulada; histórico preservado.", COR_AMARELO)
            self.carregar_dados()

        ctk.CTkButton(
            modal, text="Anular venda", fg_color=COR_VERMELHO, command=confirm
        ).pack(pady=12)

    def carregar_dados(self):
        inicio = self.entry_inicio.get().strip()
        fim = self.entry_fim.get().strip()

        totais = calcular_faturamento_sinuca(inicio, fim)
        self.card_bruto.configure(text=f"R$ {totais['bruto']:.2f}")
        self.card_repasse.configure(text=f"R$ {totais['repasse']:.2f}")
        self.card_liquido.configure(text=f"R$ {totais['liquido']:.2f}")

        for widget in self.lista_frame.winfo_children():
            widget.destroy()

        vendas = listar_fichas(inicio, fim)
        if not vendas:
            create_empty_state(
                self.lista_frame,
                "Nenhuma venda neste período",
                "Ajuste o intervalo de datas para consultar outros registros.",
            ).pack(fill="x", padx=12, pady=20)
            return

        for ficha_id, data, qtd, valor_unit, forma in vendas:
            row = ctk.CTkFrame(self.lista_frame, fg_color="transparent")
            row.pack(fill="x", pady=2, padx=10)

            total_item = qtd * valor_unit
            texto = f"{data}  •  {qtd}x R$ {valor_unit:.2f}  •  {forma}"
            ctk.CTkLabel(row, text=texto, font=("Segoe UI", 12), text_color=COR_TEXTO, anchor="w").pack(side="left", expand=True, fill="x")
            ctk.CTkLabel(row, text=f"R$ {total_item:.2f}", font=("Segoe UI", 12, "bold"), text_color=COR_VERDE).pack(side="right", padx=10)
            ctk.CTkButton(row, text="Anular", width=65, fg_color=COR_CINZA_BOTAO, hover_color=COR_VERMELHO,
                          command=lambda i=ficha_id: self.excluir(i)).pack(side="right", padx=5)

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
