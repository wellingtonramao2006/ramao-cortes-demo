"""Paleta compartilhada da interface e dos gráficos."""

import customtkinter as ctk

COR_FUNDO = "#0B0D12"
COR_CARD = "#151A24"
COR_CARD_SECUNDARIO = "#171D29"
COR_CARD_ELEVADO = "#1C2432"
COR_BORDA = "#29364A"
COR_TEXTO = "#FFFFFF"
COR_TEXTO_SECUNDARIO = "#AAAAAA"
COR_TEXTO_TERCIARIO = "#888888"
COR_HOVER = "#B91C2B"
COR_VERDE = "#2E8B57"
COR_VERDE_CLARO = "#00CC66"
COR_VERMELHO = "#E63946"
COR_AMARELO = "#FFA500"
COR_LARANJA = "#FF8C00"
COR_AZUL = "#2563EB"
COR_CINZA = "#444444"
COR_ROXO = "#7B2FBE"
COR_ROSA = "#E91E63"
COR_CIANO = "#00BCD4"
COR_PRETO = "#000000"
COR_WHATSAPP = "#25D366"
COR_WHATSAPP_HOVER = "#128C7E"
COR_CINZA_BOTAO = "#263247"
COR_CINZA_HOVER = "#34445E"
COR_TEXTO_DISCRETO = "#666666"
COR_TEXTO_FRACO = "#555555"
COR_BORDA_SUTIL = "#29364A"
COR_HOVER_VERDE = "#1a6b3c"
COR_HOVER_VERMELHO = "#B91C2B"
COR_HOVER_AZUL = "#1D4ED8"
COR_HOVER_AMARELO = "#CC8400"
COR_ERRO = "#8B0000"
COR_CINZA_GRAFICO = "#333333"
COR_ERRO_GRAFICO = "#FF4444"
COR_AZUL_GRAFICO = "#45B7D1"

FAMILIA_FONTE = "Segoe UI"
FONTE_TITULO = (FAMILIA_FONTE, 24, "bold")
FONTE_SECAO = (FAMILIA_FONTE, 20, "bold")
FONTE_CORPO = (FAMILIA_FONTE, 12)
RAIO_CARD = 14
RAIO_CONTROLE = 9

CORES_GRAFICOS = {
    "barbeiros": ["#FF6B6B", "#4ECDC4", COR_AZUL_GRAFICO, "#96CEB4", "#FFEAA7", "#DDA0DD"],
    "pagamentos": ["#FF6B6B", "#4ECDC4", COR_AZUL_GRAFICO, "#96CEB4", "#FFEAA7"],
    "metas": [COR_VERDE, COR_AMARELO, "#FF4444"],
}

# Mantém um dicionário útil para componentes que selecionam cores por papel.
PALETA = {
    "fundo": COR_FUNDO,
    "card": COR_CARD,
    "card_secundario": COR_CARD_SECUNDARIO,
    "card_elevado": COR_CARD_ELEVADO,
    "borda": COR_BORDA,
    "texto": COR_TEXTO,
    "texto_secundario": COR_TEXTO_SECUNDARIO,
    "texto_terciario": COR_TEXTO_TERCIARIO,
    "hover": COR_HOVER,
    "verde": COR_VERDE,
    "vermelho": COR_VERMELHO,
    "amarelo": COR_AMARELO,
    "azul": COR_AZUL,
    "cinza": COR_CINZA,
    "whatsapp": COR_WHATSAPP,
}


def create_card(parent, **kwargs):
    """Cria um card de conteúdo com superfícies explícitas e consistentes."""
    options = {
        "fg_color": COR_CARD,
        "corner_radius": RAIO_CARD,
        "border_width": 1,
        "border_color": COR_BORDA,
    }
    options.update(kwargs)
    return ctk.CTkFrame(parent, **options)


def create_button(parent, text, command=None, variant="secondary", **kwargs):
    """Cria uma ação com papel visual explícito, sem alterar estado ou cores depois."""
    variants = {
        "primary": (COR_VERMELHO, COR_HOVER_VERMELHO, COR_TEXTO),
        "secondary": (COR_CINZA_BOTAO, COR_CINZA_HOVER, COR_TEXTO),
        "success": (COR_VERDE, COR_HOVER_VERDE, COR_TEXTO),
        "danger": (COR_VERMELHO, COR_HOVER_VERMELHO, COR_TEXTO),
        "blue": (COR_AZUL, COR_HOVER_AZUL, COR_TEXTO),
    }
    if variant not in variants:
        raise ValueError(f"Variação de botão desconhecida: {variant}")
    fg_color, hover_color, text_color = variants[variant]
    options = {
        "text": text,
        "command": command,
        "fg_color": fg_color,
        "hover_color": hover_color,
        "text_color": text_color,
        "font": (FAMILIA_FONTE, 12, "bold"),
        "height": 38,
        "corner_radius": RAIO_CONTROLE,
    }
    options.update(kwargs)
    return ctk.CTkButton(parent, **options)


def create_entry(parent, **kwargs):
    """Cria um campo de formulário com dimensões e contorno padronizados."""
    options = {
        "height": 38,
        "corner_radius": RAIO_CONTROLE,
        "border_width": 1,
        "border_color": COR_BORDA,
        "fg_color": COR_CARD_ELEVADO,
        "font": FONTE_CORPO,
    }
    options.update(kwargs)
    return ctk.CTkEntry(parent, **options)


def create_page_header(parent, title, subtitle=None, image=None):
    """Monta o cabeçalho sem geometria imposta; retorna a área de ações."""
    header = ctk.CTkFrame(parent, fg_color="transparent")
    title_group = ctk.CTkFrame(header, fg_color="transparent")
    title_group.pack(side="left", fill="x", expand=True)
    ctk.CTkFrame(
        title_group, width=4, height=38, fg_color=COR_VERMELHO, corner_radius=2
    ).pack(side="left", padx=(0, 14))
    if image is not None:
        ctk.CTkLabel(title_group, image=image, text="").pack(
            side="left", padx=(0, 12)
        )
    text_group = ctk.CTkFrame(title_group, fg_color="transparent")
    text_group.pack(side="left", anchor="center")
    ctk.CTkLabel(
        text_group,
        text=title,
        font=FONTE_TITULO,
        text_color=COR_TEXTO,
        anchor="w",
    ).pack(anchor="w")
    if subtitle:
        ctk.CTkLabel(
            text_group,
            text=subtitle,
            font=FONTE_CORPO,
            text_color=COR_TEXTO_SECUNDARIO,
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))
    actions = ctk.CTkFrame(header, width=0, height=0, fg_color="transparent")
    actions.pack(side="right", padx=(16, 0))
    return header, actions


def create_empty_state(parent, title, description):
    """Cria um estado vazio legível que pode ser recriado em qualquer atualização."""
    frame = ctk.CTkFrame(
        parent,
        fg_color=COR_CARD,
        corner_radius=RAIO_CARD,
        border_width=1,
        border_color=COR_BORDA,
    )
    ctk.CTkLabel(
        frame,
        text="—",
        font=(FAMILIA_FONTE, 28, "bold"),
        text_color=COR_AZUL,
    ).pack(pady=(22, 4))
    ctk.CTkLabel(
        frame,
        text=title,
        font=FONTE_SECAO,
        text_color=COR_TEXTO,
    ).pack(padx=20, pady=(0, 4))
    ctk.CTkLabel(
        frame,
        text=description,
        font=FONTE_CORPO,
        text_color=COR_TEXTO_SECUNDARIO,
        wraplength=560,
        justify="center",
    ).pack(padx=20, pady=(0, 22))
    return frame


__all__ = [name for name in globals() if name.startswith("COR_")] + [
    "CORES_GRAFICOS",
    "PALETA",
    "FAMILIA_FONTE",
    "FONTE_TITULO",
    "FONTE_SECAO",
    "FONTE_CORPO",
    "RAIO_CARD",
    "RAIO_CONTROLE",
    "create_card",
    "create_button",
    "create_entry",
    "create_page_header",
    "create_empty_state",
]
