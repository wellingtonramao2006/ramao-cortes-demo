import customtkinter as ctk
from tkinter import messagebox
from urllib.parse import quote
import webbrowser
from screens.theme import (
    COR_FUNDO,
    COR_CARD,
    COR_HOVER as COR_HOVER_VERMELHO,
    COR_TEXTO,
    COR_TEXTO_SECUNDARIO as COR_TEXTO_SUB,
    COR_BORDA_SUTIL,
    COR_CINZA_BOTAO,
    COR_CINZA_HOVER,
    COR_WHATSAPP as COR_VERDE_WHATSAPP,
    COR_WHATSAPP_HOVER,
)

class WhatsAppPlugin:
    def __init__(self, master):
        self.master = master

    def abrir_modal_whatsapp(
        self, numero_predefinido=None, nome_cliente=None, mensagem_predefinida=None
    ):
        modal = ctk.CTkToplevel(self.master)
        modal.title("Enviar Mensagem via WhatsApp")
        modal.geometry("500x420")
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        titulo = f"Disparo de Mensagem para {nome_cliente}" if nome_cliente else "Disparo de Mensagem"
        ctk.CTkLabel(modal, text=titulo, font=("Montserrat", 20, "bold"), text_color=COR_TEXTO).pack(pady=(20, 5))
        ctk.CTkLabel(modal, text="Preencha os dados ou confirme o número abaixo", font=("Arial", 12), text_color=COR_TEXTO_SUB).pack(pady=(0, 15))

        frame_inputs = ctk.CTkFrame(modal, fg_color="transparent")
        frame_inputs.pack(pady=10)

        ctk.CTkLabel(frame_inputs, text="Número do cliente (com DDD):", font=("Arial", 12), text_color=COR_TEXTO_SUB).pack(anchor="w", padx=20)
        self.entry_numero = ctk.CTkEntry(frame_inputs, width=400, placeholder_text="DDD e telefone", fg_color=COR_CARD, border_color=COR_BORDA_SUTIL)
        self.entry_numero.pack(pady=5, padx=20)
        
        # Se um número foi passado, preenche ele automaticamente
        if numero_predefinido:
            self.entry_numero.delete(0, 'end')
            self.entry_numero.insert(0, numero_predefinido)

        ctk.CTkLabel(frame_inputs, text="Mensagem a ser enviada:", font=("Arial", 12), text_color=COR_TEXTO_SUB).pack(anchor="w", padx=20, pady=(10, 0))
        self.text_mensagem = ctk.CTkTextbox(frame_inputs, height=120, width=400, fg_color=COR_CARD, border_color=COR_BORDA_SUTIL, text_color=COR_TEXTO, font=("Arial", 12))
        self.text_mensagem.insert(
            "0.0",
            mensagem_predefinida
            or "Olá! Seu atendimento foi finalizado com sucesso. Agradecemos a preferência!",
        )
        self.text_mensagem.pack(pady=5, padx=20)

        btn_enviar = ctk.CTkButton(modal, text="Enviar Mensagem", fg_color=COR_VERDE_WHATSAPP, hover_color=COR_WHATSAPP_HOVER, width=250, height=40, font=("Arial", 14, "bold"), corner_radius=10, command=self.enviar_mensagem)
        btn_enviar.pack(pady=20)

        ctk.CTkButton(modal, text="Cancelar", fg_color=COR_CINZA_BOTAO, hover_color=COR_CINZA_HOVER, width=100, command=modal.destroy).pack(pady=(0, 15))

    def enviar_mensagem(self):
        numero = self.entry_numero.get().strip()
        mensagem = self.text_mensagem.get("0.0", "end").strip()

        if not numero:
            messagebox.showerror("Erro", "Por favor, digite o número do cliente.")
            return
        if not mensagem:
            messagebox.showerror("Erro", "Digite uma mensagem antes de continuar.")
            return

        numero_limpo = "".join(filter(str.isdigit, numero))
        if numero_limpo.startswith("55"):
            numero_final = numero_limpo
        else:
            numero_final = f"55{numero_limpo}"
        if len(numero_final) not in (12, 13):
            messagebox.showerror(
                "Número inválido",
                "Informe um número brasileiro com DDD e 10 ou 11 dígitos.",
            )
            return

        url = f"https://wa.me/{numero_final}?text={quote(mensagem)}"
        if not webbrowser.open(url):
            messagebox.showerror(
                "WhatsApp indisponível",
                "Não foi possível abrir o navegador para o WhatsApp.",
            )
            return
        messagebox.showinfo(
            "WhatsApp aberto",
            "Revise a conversa e a mensagem no WhatsApp e toque em Enviar.",
        )
