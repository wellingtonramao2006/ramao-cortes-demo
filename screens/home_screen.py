import customtkinter as ctk
from PIL import Image
import os
from datetime import datetime
from screens.atendimento_screen import AtendimentoScreen
from screens.agenda_screen import AgendaScreen
from screens.dashboard_screen import DashboardScreen
from screens.fechamento_screen import FechamentoScreen
from screens.mensalistas_screen import MensalistasScreen
from screens.clientes_screen import ClientesScreen
from screens.config_screen import ConfigScreen
from screens.pendentes_screen import PendentesScreen
from screens.sinuca_screen import SinucaScreen

from screens.theme import *
from utils.user_session import can_access_screen


class HomeScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)

        self.icons_path = os.path.join(os.path.dirname(__file__), "..", "icons")
        self.icons = {}
        self.logo_img = ctk.CTkImage(
            Image.open(os.path.join(self.icons_path, "ramao.png")).convert("RGBA"),
            size=(64, 64),
        )

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=42, pady=(26, 12))
        ctk.CTkLabel(header, image=self.logo_img, text="").pack(side="left", padx=(0, 14))

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.pack(side="left", anchor="center")
        ctk.CTkLabel(
            brand,
            text="RAMÃO CORTES",
            font=("Segoe UI", 24, "bold"),
            text_color=COR_TEXTO,
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="GESTÃO DA BARBEARIA",
            font=("Segoe UI", 11, "bold"),
            text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(2, 0))

        today = datetime.now()
        weekdays = (
            "segunda-feira",
            "terça-feira",
            "quarta-feira",
            "quinta-feira",
            "sexta-feira",
            "sábado",
            "domingo",
        )
        ctk.CTkLabel(
            header,
            text=f"{weekdays[today.weekday()]}, {today:%d/%m/%Y}".upper(),
            font=("Segoe UI", 11, "bold"),
            text_color=COR_TEXTO_SECUNDARIO,
        ).pack(side="right", anchor="center")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=42, pady=(8, 28))

        section, _actions = create_page_header(
            content,
            "Acesso rápido",
            "Escolha uma ferramenta para continuar",
        )
        section.pack(fill="x", pady=(0, 16))

        buttons = [
            ("Novo atendimento", "menu_atendimento.png", self.open_atendimento, "atendimento"),
            ("Agenda", "menu_agenda.png", self.open_agenda, "agenda"),
            ("Fechamento", "menu_fechamento.png", self.open_fechamento, "fechamento"),
            ("Clientes", "menu_clientes.png", self.open_clientes, "clientes"),
            ("Planos / mensalistas", "menu_planos.png", self.open_mensalistas, "planos"),
            ("Pendências", "menu_pendencias.png", self.open_pendentes, "pendencias"),
            ("Dashboard", "menu_dashboard.png", self.open_dashboard, "dashboard"),
            ("Sinuca", "menu_sinuca.png", self.open_sinuca, "sinuca"),
            ("Configurações", "menu_configuracoes.png", self.open_config, "config"),
        ]
        buttons = [item for item in buttons if can_access_screen(item[3])]

        grid = ctk.CTkFrame(content, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        column_count = 3 if len(buttons) > 4 else 2
        row_count = (len(buttons) + column_count - 1) // column_count
        for index in range(column_count):
            grid.grid_columnconfigure(index, weight=1, uniform="menu")
        for index in range(row_count):
            grid.grid_rowconfigure(index, weight=1, uniform="menu")

        for index, (label, icon_name, command, _screen) in enumerate(buttons):
            self.criar_botao_profissional(
                grid,
                label,
                icon_name,
                command,
                index // column_count,
                index % column_count,
                destaque=index == 0 and label == "Novo atendimento",
            )

    def criar_botao_profissional(
        self, parent, texto, icone_nome, comando, linha, coluna, destaque=False
    ):
        icon = Image.open(os.path.join(self.icons_path, icone_nome)).convert("RGBA")
        icon_image = ctk.CTkImage(icon, size=(52, 52))
        self.icons[icone_nome] = icon_image
        btn = ctk.CTkButton(
            parent,
            text=texto,
            image=icon_image,
            compound="top",
            fg_color=COR_CARD_ELEVADO if destaque else COR_CARD,
            hover_color=COR_HOVER_VERMELHO if destaque else COR_CARD_SECUNDARIO,
            text_color=COR_TEXTO,
            font=("Segoe UI", 13, "bold"),
            corner_radius=16,
            border_width=2 if destaque else 1,
            border_color=COR_VERMELHO if destaque else COR_BORDA,
            height=132,
            width=200,
            command=comando,
        )
        btn.grid(row=linha, column=coluna, padx=8, pady=8, sticky="nsew")

    # ==========================================================
    # NAVEGAÇÃO
    # ==========================================================
    def open_agenda(self):
        self.master.show_screen(AgendaScreen)

    def open_atendimento(self):
        self.master.show_screen(AtendimentoScreen)

    def open_dashboard(self):
        self.master.show_screen(DashboardScreen)

    def open_fechamento(self):
        self.master.show_screen(FechamentoScreen)

    def open_mensalistas(self):
        self.master.show_screen(MensalistasScreen)

    def open_clientes(self):
        self.master.show_screen(ClientesScreen)

    def open_config(self):
        self.master.show_screen(ConfigScreen)

    def open_pendentes(self):
        self.master.show_screen(PendentesScreen)

    def open_sinuca(self):
        self.master.show_screen(SinucaScreen)

    def show_toast(self, message, color=COR_VERMELHO):
        toast = ctk.CTkLabel(self, text=message, fg_color=color, corner_radius=10,
                             padx=20, pady=10, font=("Segoe UI", 14, "bold"))
        toast.place(relx=0.5, rely=0.5, anchor="center")
        self.after(2000, lambda: toast.destroy())
