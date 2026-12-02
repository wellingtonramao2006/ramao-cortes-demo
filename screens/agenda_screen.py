import customtkinter as ctk
from database.sqlite_compat import sqlite3
from datetime import datetime, timedelta
from tkinter import messagebox

from database.db_manager import (
    create_appointment,
    get_connection,
    list_appointments,
    reschedule_appointment,
    update_appointment_status,
)
from screens.theme import *
from utils.user_session import get_current_user


class AgendaScreen(ctk.CTkFrame):
    SCREEN_KEY = "agenda"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.date_value = datetime.now().date()

        header, header_actions = create_page_header(
            self, "Agenda", "Agendamentos e disponibilidade do dia"
        )
        header.pack(fill="x", padx=28, pady=(20, 12))
        create_button(
            header_actions, "Voltar", self.go_back, width=90
        ).pack(side="right")

        controls = create_card(
            self, corner_radius=RAIO_CONTROLE, border_width=0
        )
        controls.pack(fill="x", padx=28, pady=(0, 10))
        ctk.CTkButton(
            controls, text="‹", width=38, fg_color=COR_CARD_ELEVADO,
            command=lambda: self.change_day(-1),
        ).pack(side="left", padx=(12, 4), pady=12)
        self.date_entry = ctk.CTkEntry(
            controls, width=125, fg_color=COR_FUNDO, border_color=COR_BORDA
        )
        self.date_entry.pack(side="left", padx=4)
        self.date_entry.bind("<Return>", lambda _event: self.load_appointments())
        ctk.CTkButton(
            controls, text="Hoje", width=64, fg_color=COR_CARD_ELEVADO,
            command=self.go_today,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            controls, text="›", width=38, fg_color=COR_CARD_ELEVADO,
            command=lambda: self.change_day(1),
        ).pack(side="left", padx=4)
        self.day_summary = ctk.CTkLabel(
            controls, text="", text_color=COR_TEXTO_SECUNDARIO
        )
        self.day_summary.pack(side="left", padx=16)
        ctk.CTkButton(
            controls, text="+ Novo agendamento", width=175,
            fg_color=COR_VERMELHO, hover_color=COR_HOVER,
            command=self.open_new_appointment,
        ).pack(side="right", padx=12, pady=10)

        self.appointments_frame = ctk.CTkScrollableFrame(
            self, fg_color="transparent"
        )
        self.appointments_frame.pack(fill="both", expand=True, padx=28, pady=(0, 20))
        self.load_appointments()

    def change_day(self, days):
        self.date_value += timedelta(days=days)
        self.load_appointments()

    def go_today(self):
        self.date_value = datetime.now().date()
        self.load_appointments()

    def load_appointments(self):
        entered_date = self.date_entry.get().strip() if hasattr(self, "date_entry") else ""
        if entered_date:
            try:
                self.date_value = datetime.strptime(entered_date, "%Y-%m-%d").date()
            except ValueError:
                messagebox.showerror("Data inválida", "Use o formato AAAA-MM-DD.")
                return

        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, self.date_value.isoformat())
        for widget in self.appointments_frame.winfo_children():
            widget.destroy()

        try:
            appointments = list_appointments(self.date_value.isoformat())
        except Exception as error:
            messagebox.showerror("Erro na agenda", str(error))
            return

        active = sum(row[3] not in ("Cancelado", "Não compareceu") for row in appointments)
        self.day_summary.configure(
            text=f"{active} horário(s) ativo(s) · terça a domingo · 09:00–21:00"
        )
        if not appointments:
            create_empty_state(
                self.appointments_frame,
                "Agenda livre neste dia",
                "Use “Novo agendamento” para reservar um horário.",
            ).pack(fill="x", padx=12, pady=28)
            return

        for row in appointments:
            self._create_appointment_card(row)

    def _create_appointment_card(self, row):
        (
            appointment_id, start_text, duration, status, notes, client_id,
            client_name, phone, barber_id, barber_name, services,
        ) = row
        start = datetime.fromisoformat(start_text)
        card = create_card(self.appointments_frame)
        card.pack(fill="x", pady=5)

        time_box = ctk.CTkFrame(card, fg_color="transparent", width=100)
        time_box.pack(side="left", padx=(16, 8), pady=12)
        time_box.pack_propagate(False)
        ctk.CTkLabel(
            time_box, text=start.strftime("%H:%M"),
            font=("Segoe UI", 22, "bold"), text_color=COR_AZUL,
        ).pack(anchor="w")
        ctk.CTkLabel(
            time_box, text=f"{duration} min", text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w")

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=8, pady=12)
        ctk.CTkLabel(
            info, text=client_name, font=("Segoe UI", 16, "bold"),
            text_color=COR_TEXTO,
        ).pack(anchor="w")
        detail = f"{services} · {barber_name}"
        ctk.CTkLabel(
            info, text=detail, text_color=COR_TEXTO_SECUNDARIO,
            anchor="w", wraplength=500,
        ).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            info, text=status, text_color=self._status_color(status),
        ).pack(anchor="w", pady=(4, 0))
        if notes:
            ctk.CTkLabel(
                info, text=notes, text_color=COR_TEXTO_TERCIARIO,
                anchor="w", wraplength=500,
            ).pack(anchor="w", pady=(2, 0))

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(side="right", padx=12, pady=10)
        if status in ("Agendado", "Confirmado"):
            if status == "Agendado":
                create_button(
                    actions,
                    "Confirmar",
                    lambda item=appointment_id: self.change_status(
                        item, "Confirmado"
                    ),
                    variant="blue",
                    width=90,
                ).pack(side="left", padx=3)
            create_button(
                actions,
                "Remarcar",
                lambda item=appointment_id, value=start: self.reschedule(
                    item, value
                ),
                width=82,
            ).pack(side="left", padx=3)
            create_button(
                actions,
                "Concluir",
                lambda item=appointment_id: self.start_checkout(item),
                variant="success",
                width=82,
            ).pack(side="left", padx=3)
            create_button(
                actions,
                "Cancelar",
                lambda item=appointment_id: self.change_status(
                    item, "Cancelado"
                ),
                variant="danger",
                width=82,
            ).pack(side="left", padx=3)
            create_button(
                actions,
                "Faltou",
                lambda item=appointment_id: self.change_status(
                    item, "Não compareceu"
                ),
                width=66,
            ).pack(side="left", padx=3)
            if phone:
                ctk.CTkButton(
                    actions, text="WhatsApp", width=88,
                    fg_color=COR_WHATSAPP, hover_color=COR_WHATSAPP_HOVER,
                    corner_radius=RAIO_CONTROLE, height=38,
                    command=lambda number=phone, name=client_name, value=start:
                        self.send_reminder(number, name, value),
                ).pack(side="left", padx=3)

    @staticmethod
    def _status_color(status):
        return {
            "Agendado": COR_AZUL,
            "Confirmado": COR_VERDE,
            "Concluído": COR_TEXTO_SECUNDARIO,
            "Cancelado": COR_VERMELHO,
            "Não compareceu": COR_AMARELO,
        }.get(status, COR_TEXTO_SECUNDARIO)

    def change_status(self, appointment_id, status):
        if status == "Cancelado" and not messagebox.askyesno(
            "Cancelar agendamento", "Deseja cancelar este horário?"
        ):
            return
        try:
            update_appointment_status(appointment_id, status)
        except (ValueError, RuntimeError, sqlite3.Error) as error:
            messagebox.showerror("Não foi possível atualizar", str(error))
            return
        self.load_appointments()

    def start_checkout(self, appointment_id):
        from screens.atendimento_screen import AtendimentoScreen

        self.master.show_screen(
            AtendimentoScreen, appointment_id=appointment_id
        )

    def reschedule(self, appointment_id, start):
        modal = ctk.CTkToplevel(self)
        modal.title("Remarcar horário")
        modal.geometry("340x230")
        modal.transient(self.winfo_toplevel())
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        ctk.CTkLabel(
            modal, text="ESCOLHA O NOVO HORÁRIO",
            font=("Segoe UI", 16, "bold"), text_color=COR_TEXTO,
        ).pack(pady=(20, 12))
        date_entry = ctk.CTkEntry(modal, placeholder_text="AAAA-MM-DD", width=220)
        date_entry.insert(0, start.date().isoformat())
        date_entry.pack(pady=6)
        time_entry = ctk.CTkEntry(modal, placeholder_text="HH:MM", width=220)
        time_entry.insert(0, start.strftime("%H:%M"))
        time_entry.pack(pady=6)

        def save():
            try:
                new_start = datetime.strptime(
                    f"{date_entry.get().strip()} {time_entry.get().strip()}",
                    "%Y-%m-%d %H:%M",
                )
                reschedule_appointment(
                    appointment_id, new_start.isoformat(sep=" ")
                )
            except (ValueError, RuntimeError, sqlite3.Error) as error:
                messagebox.showerror("Não foi possível remarcar", str(error))
                return
            modal.destroy()
            self.load_appointments()

        ctk.CTkButton(
            modal, text="Salvar novo horário", fg_color=COR_AZUL,
            command=save,
        ).pack(pady=12)

    def open_new_appointment(self):
        conn = get_connection(auto_backup=False)
        try:
            barbers = conn.execute(
                "SELECT id, nome FROM barbeiros WHERE ativo = 1 ORDER BY nome"
            ).fetchall()
            services = conn.execute(
                "SELECT id, nome, preco_sugerido, duracao_min FROM servicos "
                "WHERE ativo = 1 ORDER BY nome"
            ).fetchall()
        finally:
            conn.close()
        user = get_current_user()
        if user.role == "barbeiro":
            barbers = [barber for barber in barbers if barber[0] == user.barber_id]
        if not barbers or not services:
            messagebox.showwarning(
                "Cadastro incompleto",
                "Cadastre pelo menos um barbeiro ativo e um serviço antes de agendar.",
            )
            return

        modal = ctk.CTkToplevel(self)
        modal.title("Novo agendamento")
        modal.geometry("540x720")
        modal.minsize(480, 650)
        modal.transient(self.winfo_toplevel())
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)
        body = ctk.CTkScrollableFrame(modal, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=15)
        ctk.CTkLabel(
            body, text="NOVO AGENDAMENTO",
            font=("Segoe UI", 20, "bold"), text_color=COR_TEXTO,
        ).pack(anchor="w", pady=(2, 12))

        def field(label, placeholder=""):
            ctk.CTkLabel(
                body, text=label, text_color=COR_TEXTO_SECUNDARIO,
            ).pack(anchor="w", pady=(7, 3))
            entry = ctk.CTkEntry(
                body, placeholder_text=placeholder, fg_color=COR_CARD,
                border_color=COR_BORDA,
            )
            entry.pack(fill="x")
            return entry

        client_entry = field("Cliente", "Nome completo")
        phone_entry = field("Telefone / WhatsApp (opcional)", "(11) 99999-9999")

        ctk.CTkLabel(
            body, text="Barbeiro", text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(9, 3))
        barber_by_name = {name: barber_id for barber_id, name in barbers}
        barber_menu = ctk.CTkOptionMenu(
            body, values=list(barber_by_name), fg_color=COR_CARD,
            button_color=COR_AZUL, dropdown_fg_color=COR_CARD,
        )
        barber_menu.pack(fill="x")

        date_entry = field("Data", "AAAA-MM-DD")
        date_entry.insert(0, self.date_value.isoformat())
        time_entry = field("Horário", "HH:MM")
        time_entry.insert(0, "09:00")

        ctk.CTkLabel(
            body, text="Serviços", text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(9, 3))
        service_by_name = {row[1]: row for row in services}
        service_names = list(service_by_name)
        service_menu = ctk.CTkOptionMenu(
            body, values=service_names, fg_color=COR_CARD,
            button_color=COR_AZUL, dropdown_fg_color=COR_CARD,
        )
        service_menu.pack(fill="x")
        selected_services = {}
        selected_frame = ctk.CTkFrame(body, fg_color="transparent")
        selected_frame.pack(fill="x", pady=5)
        total_label = ctk.CTkLabel(
            body, text="Duração: 0 min · Estimativa: R$ 0,00",
            text_color=COR_AZUL, font=("Segoe UI", 12, "bold"),
        )
        total_label.pack(anchor="w", pady=3)

        save_button = None

        def refresh_services():
            for widget in selected_frame.winfo_children():
                widget.destroy()
            duration = sum(max(1, int(row[3] or 30)) for row in selected_services.values())
            total = sum(float(row[2] or 0) for row in selected_services.values())
            for service_id, row in selected_services.items():
                line = ctk.CTkFrame(selected_frame, fg_color=COR_CARD)
                line.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    line, text=f"{row[1]} · {row[3] or 30} min",
                    text_color=COR_TEXTO,
                ).pack(side="left", padx=8, pady=5)
                ctk.CTkButton(
                    line, text="Remover", width=68, fg_color=COR_VERMELHO,
                    command=lambda item=service_id: remove_service(item),
                ).pack(side="right", padx=5, pady=3)
            total_label.configure(
                text=f"Duração: {duration} min · Estimativa: R$ {total:.2f}"
            )
            if save_button is not None:
                save_button.configure(
                    state="normal" if selected_services else "disabled"
                )

        def add_service(_choice=None):
            row = service_by_name[service_menu.get()]
            selected_services[row[0]] = row
            refresh_services()

        def remove_service(service_id):
            selected_services.pop(service_id, None)
            refresh_services()

        ctk.CTkButton(
            body, text="Adicionar serviço", fg_color=COR_AZUL,
            command=add_service,
        ).pack(anchor="w", pady=(4, 2))
        service_menu.set(service_names[0])

        ctk.CTkLabel(
            body, text="Observações (opcional)",
            text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(9, 3))
        notes = ctk.CTkTextbox(
            body, height=75, fg_color=COR_CARD, border_color=COR_BORDA,
        )
        notes.pack(fill="x")

        def save():
            if not selected_services:
                messagebox.showwarning(
                    "Serviço obrigatório",
                    "Selecione pelo menos um serviço antes de salvar.",
                    parent=modal,
                )
                return
            try:
                start = datetime.strptime(
                    f"{date_entry.get().strip()} {time_entry.get().strip()}",
                    "%Y-%m-%d %H:%M",
                )
                create_appointment(
                    client_entry.get(),
                    phone_entry.get(),
                    barber_by_name[barber_menu.get()],
                    start.isoformat(sep=" "),
                    list(selected_services),
                    notes.get("1.0", "end").strip(),
                )
            except (ValueError, RuntimeError, sqlite3.Error) as error:
                messagebox.showerror("Não foi possível agendar", str(error))
                return
            modal.destroy()
            self.date_value = start.date()
            self.load_appointments()

        save_button = ctk.CTkButton(
            body, text="Salvar agendamento", fg_color=COR_VERMELHO,
            hover_color=COR_HOVER, height=42, command=save,
            state="disabled",
        )
        save_button.pack(fill="x", pady=(14, 5))

    def send_reminder(self, phone, name, start):
        try:
            from plugins.whatsapp import WhatsAppPlugin

            message = (
                f"Olá, {name}! Lembrando do seu horário na Ramão Cortes "
                f"em {start.strftime('%d/%m às %H:%M')}. Esperamos você!"
            )
            WhatsAppPlugin(self.winfo_toplevel()).abrir_modal_whatsapp(
                numero_predefinido=phone,
                nome_cliente=name,
                mensagem_predefinida=message,
            )
        except ImportError as error:
            messagebox.showerror("WhatsApp indisponível", str(error))

    def go_back(self):
        from screens.home_screen import HomeScreen

        self.master.show_screen(HomeScreen)
