import customtkinter as ctk
from database import db_manager
from database.db_manager import (
    database_encryption_state,
    encrypt_database_file,
    get_backup_dir,
    get_connection,
    get_db_path,
    set_backup_dir,
    validate_encrypted_database,
)
from database.sqlite_compat import sqlite3
from utils.employee_auth import (
    create_employee,
    deactivate_employee,
    list_employees,
)
from utils.backup_utils import make_backup
from tkinter import messagebox
import os
import shutil
import subprocess
import sys
from datetime import datetime
from tkinter import filedialog
from PIL import Image

from screens.theme import *
from utils.admin_auth import (
    change_admin_pin,
    has_admin_pin,
    set_admin_pin,
    verify_admin_pin,
)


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


class ConfigScreen(ctk.CTkFrame):
    SCREEN_KEY = "config"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.is_unlocked = False
        self.meta_mensal = 7000.0

        self.icons_path = os.path.join(os.path.dirname(__file__), '..', 'icons')
        self.logo_ramao = None
        self.logo_wmr = None

        try:
            logo_path = os.path.join(self.icons_path, 'ramao.png')
            if os.path.exists(logo_path):
                pil_logo = Image.open(logo_path).convert("RGBA")
                self.logo_ramao = ctk.CTkImage(pil_logo, size=(70, 70))
        except:
            pass

        try:
            wmr_path = os.path.join(self.icons_path, 'wmrlogo.png')
            if os.path.exists(wmr_path):
                pil_wmr = Image.open(wmr_path).convert("RGBA")
                self.logo_wmr = ctk.CTkImage(pil_wmr, size=(50, 50))
        except:
            pass

        top_frame, right_frame = create_page_header(
            self, "Configurações", "Preferências, acessos e segurança do sistema"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))

        self.btn_edit = create_button(
            right_frame, "Editar", self.toggle_edit_mode, width=80
        )
        self.btn_edit.pack(side="left", padx=5)

        self.btn_voltar = create_button(
            right_frame, "Voltar", self.go_back, width=80
        )
        self.btn_voltar.pack(side="left", padx=5)

        self.login_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.login_frame.pack(expand=True)

        self.pin_setup_required = not has_admin_pin()
        self.lbl_pin_prompt = ctk.CTkLabel(
            self.login_frame,
            text="Crie o PIN do administrador (6 a 12 dígitos):"
            if self.pin_setup_required
            else "Digite o PIN do administrador para editar:",
            font=("Segoe UI", 14),
            text_color=COR_TEXTO_SECUNDARIO,
        )
        self.lbl_pin_prompt.pack(pady=20)

        self.entry_senha = create_entry(self.login_frame, placeholder_text="PIN", show="*",
                                        width=250, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_senha.pack(pady=10)
        self.entry_senha.bind("<Return>", lambda e: self.check_password())

        self.entry_confirmacao_pin = create_entry(
            self.login_frame,
            placeholder_text="Confirme o novo PIN",
            show="*",
            width=250,
            fg_color=COR_CARD,
            border_color=COR_BORDA,
        )
        if self.pin_setup_required:
            self.entry_senha.configure(placeholder_text="Novo PIN")
            self.entry_confirmacao_pin.pack(pady=10)
            self.entry_confirmacao_pin.bind(
                "<Return>", lambda _event: self.check_password()
            )

        ctk.CTkButton(self.login_frame, text="Acessar", fg_color=COR_VERDE, width=150,
                      command=self.check_password).pack(pady=10)
        self.btn_change_pin = None
        if not self.pin_setup_required:
            self.btn_change_pin = ctk.CTkButton(
                self.login_frame,
                text="Alterar PIN",
                fg_color=COR_CINZA_BOTAO,
                width=150,
                command=self.open_pin_change,
            )
            self.btn_change_pin.pack(pady=(0, 10))

        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=30, pady=10)
        self.content_frame.pack_forget()

        self.toast_label = ctk.CTkLabel(self, text="", fg_color=COR_CARD, corner_radius=10,
                                        padx=20, pady=10, border_width=1, border_color=COR_BORDA)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.toast_label.place_forget()
        self.after_id = None

    def toggle_edit_mode(self):
        if self.is_unlocked:
            self.is_unlocked = False
            self.btn_edit.configure(fg_color=COR_CINZA, text="Editar")
            self.content_frame.pack_forget()
            self.login_frame.pack(expand=True)
        else:
            self.check_password()

    def check_password(self):
        pin = self.entry_senha.get()
        if not has_admin_pin():
            confirmation = self.entry_confirmacao_pin.get()
            if pin != confirmation:
                self.show_toast("Os PINs não conferem.", COR_VERMELHO)
                return
            try:
                set_admin_pin(pin)
            except ValueError as error:
                self.show_toast(str(error), COR_VERMELHO)
                return
            self.pin_setup_required = False
            self.lbl_pin_prompt.configure(
                text="Digite o PIN do administrador para editar:"
            )
            self.entry_senha.configure(placeholder_text="PIN")
            self.entry_confirmacao_pin.pack_forget()
            self.btn_change_pin = ctk.CTkButton(
                self.login_frame,
                text="Alterar PIN",
                fg_color=COR_CINZA_BOTAO,
                width=150,
                command=self.open_pin_change,
            )
            self.btn_change_pin.pack(pady=(0, 10))
        elif not verify_admin_pin(pin):
            self.show_toast("PIN incorreto.", COR_VERMELHO)
            self.entry_senha.delete(0, "end")
            return

        if not self.is_unlocked:
            self.is_unlocked = True
            self.btn_edit.configure(fg_color=COR_VERDE, text="Bloquear")
            self.login_frame.pack_forget()
            self.build_content()
            self.show_toast("Acesso liberado.", COR_VERDE)

    def open_pin_change(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Alterar PIN do administrador")
        modal.geometry("340x300")
        modal.transient(self.winfo_toplevel())
        modal.grab_set()
        modal.configure(fg_color=COR_FUNDO)

        fields = []
        for label, placeholder in (
            ("PIN atual", "PIN atual"),
            ("Novo PIN", "6 a 12 dígitos"),
            ("Confirme o novo PIN", "Confirmação"),
        ):
            ctk.CTkLabel(
                modal, text=label, text_color=COR_TEXTO_SECUNDARIO
            ).pack(anchor="w", padx=24, pady=(10, 2))
            entry = create_entry(
                modal, show="*", placeholder_text=placeholder, fg_color=COR_CARD
            )
            entry.pack(fill="x", padx=24)
            fields.append(entry)

        def save():
            current_pin, new_pin, confirmation = (entry.get() for entry in fields)
            if new_pin != confirmation:
                messagebox.showerror(
                    "PIN não alterado", "Os novos PINs não conferem.", parent=modal
                )
                return
            try:
                change_admin_pin(current_pin, new_pin)
            except ValueError as error:
                messagebox.showerror("PIN não alterado", str(error), parent=modal)
                return
            modal.destroy()
            self.show_toast("PIN do administrador alterado.", COR_VERDE)

        ctk.CTkButton(
            modal, text="Salvar novo PIN", fg_color=COR_VERDE, command=save
        ).pack(pady=18)

    def build_content(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        self.content_frame.pack(fill="both", expand=True)

        self.tabview = ctk.CTkTabview(
            self.content_frame,
            fg_color=COR_FUNDO,
            border_width=1,
            border_color=COR_BORDA,
            corner_radius=RAIO_CARD,
            segmented_button_fg_color=COR_CARD,
            segmented_button_selected_color=COR_VERMELHO,
            segmented_button_selected_hover_color=COR_HOVER_VERMELHO,
            segmented_button_unselected_color=COR_CARD_ELEVADO,
            segmented_button_unselected_hover_color=COR_CINZA_BOTAO,
            segmented_button_font=(FAMILIA_FONTE, 12, "bold"),
            text_color=COR_TEXTO,
        )
        self.tabview.pack(fill="both", expand=True)

        self.tabview.add("Servicos")
        self.tabview.add("Barbeiros")
        self.tabview.add("Planos")
        self.tabview.add("Backup")
        self.tabview.add("Geral")
        self.tabview.add("Auditoria")
        self.tabview.add("Funcionários")
        self.tabview.add("Creditos")

        self.build_services_tab()
        self.build_barbers_tab()
        self.build_plans_tab()
        self.build_backup_tab()
        self.build_general_tab()
        self.build_audit_tab()
        self.build_employees_tab()
        self.build_credits_tab()

        btn_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        btn_frame.pack(fill="x", pady=10)

        ctk.CTkButton(btn_frame, text="Salvar Alteracoes", fg_color=COR_VERDE, width=200,
                      hover_color=COR_HOVER_VERDE, command=self.save_all).pack(pady=10)

    def build_audit_tab(self):
        frame = self.tabview.tab("Auditoria")
        ctk.CTkLabel(
            frame,
            text="Últimas alterações e anulações (até 200 registros)",
            text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", padx=12, pady=(12, 6))
        logs_frame = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        logs_frame.pack(fill="both", expand=True, padx=10, pady=5)

        conn = get_connection(auto_backup=False)
        try:
            rows = conn.execute(
                "SELECT criado_em, evento, entidade, entidade_id, detalhe "
                "FROM audit_log ORDER BY id DESC LIMIT 200"
            ).fetchall()
        except sqlite3.Error as error:
            messagebox.showerror(
                "Falha ao carregar auditoria", str(error), parent=self
            )
            return
        finally:
            conn.close()

        if not rows:
            create_empty_state(
                logs_frame,
                "Sem alterações registradas",
                "Eventos administrativos aparecerão aqui quando houver atividade.",
            ).pack(fill="x", padx=12, pady=20)
            return

        for created_at, event, entity, entity_id, detail in rows:
            card = create_card(
                logs_frame, corner_radius=RAIO_CONTROLE
            )
            card.pack(fill="x", pady=3)
            ctk.CTkLabel(
                card,
                text=f"{created_at} · {event} · {entity} #{entity_id or '-'}",
                text_color=COR_AZUL,
                font=("Segoe UI", 11, "bold"),
            ).pack(anchor="w", padx=10, pady=(7, 2))
            ctk.CTkLabel(
                card,
                text=detail,
                text_color=COR_TEXTO,
                anchor="w",
                justify="left",
                wraplength=800,
            ).pack(anchor="w", padx=10, pady=(0, 7))

    def build_employees_tab(self):
        frame = self.tabview.tab("Funcionários")
        for widget in frame.winfo_children():
            widget.destroy()

        ctk.CTkLabel(
            frame,
            text="Contas com PIN individual. Contas inativadas preservam o histórico.",
            text_color=COR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", padx=12, pady=(12, 6))

        form = create_card(frame, corner_radius=RAIO_CONTROLE, border_width=0)
        form.pack(fill="x", padx=10, pady=6)
        self.employee_name = create_entry(
            form, placeholder_text="Nome do funcionário", width=190
        )
        self.employee_name.pack(side="left", padx=(12, 6), pady=12)

        self.employee_role = ctk.CTkOptionMenu(
            form,
            values=["Recepção", "Barbeiro"],
            command=self._employee_role_changed,
        )
        self.employee_role.pack(side="left", padx=6, pady=12)

        conn = get_connection(auto_backup=False)
        try:
            barbers = conn.execute(
                "SELECT id, nome FROM barbeiros WHERE ativo = 1 ORDER BY nome"
            ).fetchall()
        finally:
            conn.close()
        self.employee_barbers = {name: barber_id for barber_id, name in barbers}
        barber_names = list(self.employee_barbers) or ["Nenhum barbeiro ativo"]
        self.employee_barber = ctk.CTkOptionMenu(
            form, values=barber_names, width=170
        )
        self.employee_barber.pack(side="left", padx=6, pady=12)
        self.employee_barber.configure(
            state="normal" if barbers else "disabled"
        )

        self.employee_pin = create_entry(
            form, placeholder_text="PIN (6 a 12 dígitos)", show="*", width=170
        )
        self.employee_pin.pack(side="left", padx=6, pady=12)
        ctk.CTkButton(
            form,
            text="Criar conta",
            fg_color=COR_VERDE,
            command=self._create_employee,
        ).pack(side="left", padx=(6, 12), pady=12)

        self.employee_role.set("Recepção")
        self._employee_role_changed("Recepção")
        self.employee_list = ctk.CTkScrollableFrame(
            frame, fg_color="transparent"
        )
        self.employee_list.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        try:
            employees = list_employees()
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror(
                "Falha ao carregar funcionários", str(error), parent=self
            )
            return

        if not employees:
            create_empty_state(
                self.employee_list,
                "Nenhuma conta de funcionário",
                "Adicione uma conta para liberar o acesso individual da equipe.",
            ).pack(fill="x", padx=12, pady=16)
            return
        for employee_id, name, role, _barber_id, barber_name, active in employees:
            row = create_card(
                self.employee_list,
                fg_color=COR_CARD_ELEVADO,
                corner_radius=RAIO_CONTROLE,
                border_width=0,
            )
            row.pack(fill="x", pady=3)
            description = "Recepção" if role == "recepcao" else f"Barbeiro · {barber_name}"
            status = "Ativo" if active else "Inativo"
            ctk.CTkLabel(
                row,
                text=f"{name} · {description} · {status}",
                text_color=COR_TEXTO,
            ).pack(side="left", padx=12, pady=9)
            if active:
                ctk.CTkButton(
                    row,
                    text="Inativar",
                    width=90,
                    fg_color=COR_VERMELHO,
                    command=lambda item=employee_id, label=name:
                        self._deactivate_employee(item, label),
                ).pack(side="right", padx=8, pady=6)

    def _employee_role_changed(self, role):
        if hasattr(self, "employee_barber"):
            self.employee_barber.configure(
                state="normal" if role == "Barbeiro" and self.employee_barbers else "disabled"
            )

    def _create_employee(self):
        role_label = self.employee_role.get()
        role = "recepcao" if role_label == "Recepção" else "barbeiro"
        barber_id = (
            self.employee_barbers.get(self.employee_barber.get())
            if role == "barbeiro"
            else None
        )
        try:
            create_employee(
                self.employee_name.get(),
                role,
                self.employee_pin.get(),
                barber_id,
            )
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror(
                "Conta não criada", str(error), parent=self
            )
            return
        self.show_toast("Conta de funcionário criada.", COR_VERDE)
        self.build_employees_tab()

    def _deactivate_employee(self, employee_id, name):
        if not messagebox.askyesno(
            "Inativar funcionário",
            f"A conta de {name} deixará de poder entrar. Continuar?",
            parent=self,
        ):
            return
        try:
            deactivate_employee(employee_id)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror(
                "Conta não inativada", str(error), parent=self
            )
            return
        self.show_toast("Conta inativada; o histórico foi preservado.", COR_VERDE)
        self.build_employees_tab()

    def build_services_tab(self):
        frame = self.tabview.tab("Servicos")
        self.service_entries = []

        for widget in frame.winfo_children():
            widget.destroy()

        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(top, text="GERENCIAR SERVICOS", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(side="left")
        ctk.CTkButton(top, text="+ Adicionar", fg_color=COR_VERDE, width=120,
                      command=self.add_service_row).pack(side="right")

        self.services_list = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        self.services_list.pack(fill="both", expand=True, padx=10, pady=5)

        header = ctk.CTkFrame(self.services_list, fg_color=COR_CARD, corner_radius=6)
        header.pack(fill="x", pady=2)
        ctk.CTkLabel(header, text="Servico", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=180).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Preco", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=100).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Minutos", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=70).pack(side="left", padx=5, pady=5)
        ctk.CTkLabel(header, text="Status", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=80).pack(side="left", padx=10, pady=5)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT id, nome, preco_sugerido, ativo, duracao_min FROM servicos ORDER BY nome'
        )
        servicos = cursor.fetchall()
        conn.close()

        if servicos:
            for s_id, nome, preco, ativo, duracao in servicos:
                self._add_service_row(s_id, nome, preco, ativo, duracao)
        else:
            create_empty_state(
                self.services_list,
                "Nenhum serviço cadastrado",
                "Cadastre os serviços oferecidos pela barbearia.",
            ).pack(fill="x", padx=12, pady=16)

    def _add_service_row(self, s_id, nome, preco, ativo, duracao):
        row = ctk.CTkFrame(self.services_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        entry_nome = create_entry(row, width=180, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_nome.insert(0, nome)
        entry_nome.pack(side="left", padx=5)

        entry_preco = create_entry(row, width=100, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_preco.insert(0, f"{preco:.2f}")
        entry_preco.pack(side="left", padx=5)

        entry_duracao = create_entry(row, width=70, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_duracao.insert(0, str(duracao or 30))
        entry_duracao.pack(side="left", padx=5)

        var_status = ctk.BooleanVar(value=bool(ativo))
        chk_status = ctk.CTkCheckBox(row, text="Ativo", variable=var_status,
                                     fg_color=COR_VERDE, text_color=COR_TEXTO)
        chk_status.pack(side="left", padx=5)

        self.service_entries.append({
            'id': s_id,
            'nome': entry_nome,
            'preco': entry_preco,
            'duracao': entry_duracao,
            'ativo': var_status,
            'novo': False,
            'row': row
        })

    def add_service_row(self):
        row = ctk.CTkFrame(self.services_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        entry_nome = create_entry(row, width=180, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_nome.pack(side="left", padx=5)

        entry_preco = create_entry(row, width=100, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_preco.pack(side="left", padx=5)

        entry_duracao = create_entry(row, width=70, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_duracao.insert(0, "30")
        entry_duracao.pack(side="left", padx=5)

        var_status = ctk.BooleanVar(value=True)
        chk_status = ctk.CTkCheckBox(row, text="Ativo", variable=var_status,
                                     fg_color=COR_VERDE, text_color=COR_TEXTO)
        chk_status.pack(side="left", padx=5)

        self.service_entries.append({
            'id': None,
            'nome': entry_nome,
            'preco': entry_preco,
            'duracao': entry_duracao,
            'ativo': var_status,
            'novo': True,
            'row': row
        })

        entry_nome.focus()

    def build_barbers_tab(self):
        frame = self.tabview.tab("Barbeiros")
        self.barber_entries = []

        for widget in frame.winfo_children():
            widget.destroy()

        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(top, text="GERENCIAR BARBEIROS", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(side="left")
        ctk.CTkButton(top, text="+ Adicionar", fg_color=COR_VERDE, width=120,
                      command=self.add_barber_row).pack(side="right")

        self.barbers_list = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        self.barbers_list.pack(fill="both", expand=True, padx=10, pady=5)

        header = ctk.CTkFrame(self.barbers_list, fg_color=COR_CARD, corner_radius=6)
        header.pack(fill="x", pady=2)
        ctk.CTkLabel(header, text="Nome", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=160).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Chave Pix", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=180).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Status", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=80).pack(side="left", padx=10, pady=5)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, ativo, chave_pix FROM barbeiros ORDER BY nome')
        barbeiros = cursor.fetchall()
        conn.close()

        if barbeiros:
            for b_id, nome, ativo, chave_pix in barbeiros:
                self._add_barber_row(b_id, nome, ativo, chave_pix)
        else:
            create_empty_state(
                self.barbers_list,
                "Nenhum barbeiro cadastrado",
                "Cadastre a equipe para associar atendimentos e horários.",
            ).pack(fill="x", padx=12, pady=16)

    def _add_barber_row(self, b_id, nome, ativo, chave_pix):
        row = ctk.CTkFrame(self.barbers_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        entry_nome = create_entry(row, width=160, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_nome.insert(0, nome)
        entry_nome.pack(side="left", padx=5)

        entry_pix = create_entry(row, width=180, fg_color=COR_CARD, border_color=COR_BORDA,
                                 placeholder_text="CPF, celular, e-mail")
        if chave_pix:
            entry_pix.insert(0, chave_pix)
        entry_pix.pack(side="left", padx=5)

        var_status = ctk.BooleanVar(value=bool(ativo))
        chk_status = ctk.CTkCheckBox(row, text="Ativo", variable=var_status,
                                     fg_color=COR_VERDE, text_color=COR_TEXTO)
        chk_status.pack(side="left", padx=5)

        self.barber_entries.append({
            'id': b_id,
            'nome': entry_nome,
            'pix': entry_pix,
            'ativo': var_status,
            'novo': False,
            'row': row
        })

    def add_barber_row(self):
        row = ctk.CTkFrame(self.barbers_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        entry_nome = create_entry(row, width=160, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_nome.pack(side="left", padx=5)

        entry_pix = create_entry(row, width=180, fg_color=COR_CARD, border_color=COR_VERDE,
                                 placeholder_text="CPF, celular, e-mail")
        entry_pix.pack(side="left", padx=5)

        var_status = ctk.BooleanVar(value=True)
        chk_status = ctk.CTkCheckBox(row, text="Ativo", variable=var_status,
                                     fg_color=COR_VERDE, text_color=COR_TEXTO)
        chk_status.pack(side="left", padx=5)

        self.barber_entries.append({
            'id': None,
            'nome': entry_nome,
            'pix': entry_pix,
            'ativo': var_status,
            'novo': True,
            'row': row
        })

        entry_nome.focus()

    # ==========================================================
    # PLANOS - CORRIGIDO
    # ==========================================================
    def build_plans_tab(self):
        """Constrói a aba de Planos - COM ENTRY (EDITÁVEL)"""
        frame = self.tabview.tab("Planos")
        self.plans_entries = []

        # Limpa a aba
        for widget in frame.winfo_children():
            widget.destroy()


        # ==========================================================
        # TOPO
        # ==========================================================
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(top, text="GERENCIAR PLANOS", font=("Segoe UI", 14, "bold"),
                     text_color=COR_TEXTO).pack(side="left")

        ctk.CTkButton(top, text="+ Adicionar", fg_color=COR_VERDE, width=120,
                      command=self.add_plan_row).pack(side="right")

        # ==========================================================
        # LISTA
        # ==========================================================
        list_container = ctk.CTkFrame(frame, fg_color="transparent")
        list_container.pack(fill="both", expand=True, padx=10, pady=5)

        self.plans_list = ctk.CTkScrollableFrame(list_container, fg_color="transparent")
        self.plans_list.pack(fill="both", expand=True)

        # Cabeçalho
        header = ctk.CTkFrame(self.plans_list, fg_color=COR_CARD, corner_radius=6)
        header.pack(fill="x", pady=2)
        ctk.CTkLabel(header, text="Nome", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=130).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Preco", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=90).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Usos", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=60).pack(side="left", padx=10, pady=5)
        ctk.CTkLabel(header, text="Validade", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO,
                     width=90).pack(side="left", padx=10, pady=5)

        # ==========================================================
        # CARREGA PLANOS (USANDO ENTRY)
        # ==========================================================
        try:
            # Usando o mesmo banco da raiz que o save_all()
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT id, nome, preco, qtd_uso, validade_dias FROM planos ORDER BY preco')
            planos = cursor.fetchall()
            conn.close()


            if planos:
                for p in planos:
                    self._add_plan_row(p[0], p[1], p[2], p[3], p[4])
            else:
                create_empty_state(
                    self.plans_list,
                    "Nenhum plano cadastrado",
                    "Crie um plano para disponibilizar contratos aos clientes.",
                ).pack(fill="x", padx=12, pady=16)
        except sqlite3.Error as e:
            ctk.CTkLabel(self.plans_list, text=f"ERRO: {str(e)}", 
                         text_color=COR_VERMELHO).pack(pady=20)

    def _add_plan_row(self, p_id, nome, preco, qtd_uso, validade):
        """Adiciona uma linha de plano na lista (editável)"""
        row = ctk.CTkFrame(self.plans_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        # Nome (ENTRY)
        entry_nome = create_entry(row, width=130, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_nome.insert(0, nome)
        entry_nome.pack(side="left", padx=5)

        # Preco (ENTRY)
        entry_preco = create_entry(row, width=90, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_preco.insert(0, f"{preco:.2f}")
        entry_preco.pack(side="left", padx=5)

        # Usos (ENTRY)
        entry_usos = create_entry(row, width=60, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_usos.insert(0, str(qtd_uso))
        entry_usos.pack(side="left", padx=5)

        # Validade (ENTRY)
        entry_validade = create_entry(row, width=90, fg_color=COR_CARD, border_color=COR_BORDA)
        entry_validade.insert(0, str(validade))
        entry_validade.pack(side="left", padx=5)

        self.plans_entries.append({
            'id': p_id,
            'nome': entry_nome,
            'preco': entry_preco,
            'usos': entry_usos,
            'validade': entry_validade,
            'novo': False,
            'row': row
        })

    def add_plan_row(self):
        """Adiciona uma nova linha para cadastrar um plano"""
        row = ctk.CTkFrame(self.plans_list, fg_color="transparent")
        row.pack(fill="x", pady=2)

        entry_nome = create_entry(row, width=130, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_nome.insert(0, "Novo Plano")
        entry_nome.pack(side="left", padx=5)

        entry_preco = create_entry(row, width=90, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_preco.pack(side="left", padx=5)

        entry_usos = create_entry(row, width=60, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_usos.insert(0, "4")
        entry_usos.pack(side="left", padx=5)

        entry_validade = create_entry(row, width=90, fg_color=COR_CARD, border_color=COR_VERDE)
        entry_validade.insert(0, "30")
        entry_validade.pack(side="left", padx=5)

        self.plans_entries.append({
            'id': None,
            'nome': entry_nome,
            'preco': entry_preco,
            'usos': entry_usos,
            'validade': entry_validade,
            'novo': True,
            'row': row
        })

        entry_preco.focus()

    def build_backup_tab(self):
        frame = self.tabview.tab("Backup")
        for widget in frame.winfo_children():
            widget.destroy()

        info_frame = create_card(frame)
        info_frame.pack(fill="x", padx=20, pady=20)

        ctk.CTkLabel(info_frame, text="GERENCIAR BACKUP", font=("Segoe UI", 16, "bold"),
                     text_color=COR_TEXTO).pack(pady=15)

        ctk.CTkLabel(info_frame, text="Crie um backup manual do banco de dados ou restaure",
                     font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack()

        db_path = get_db_path()
        backup_dir = get_backup_dir()
        ctk.CTkLabel(
            info_frame,
            text=f"Banco local: {db_path}",
            font=("Segoe UI", 10),
            text_color=COR_TEXTO_SECUNDARIO,
            wraplength=700,
        ).pack(pady=(8, 2))
        ctk.CTkLabel(
            info_frame,
            text=f"Destino dos backups: {backup_dir}",
            font=("Segoe UI", 10),
            text_color=COR_TEXTO_SECUNDARIO,
            wraplength=700,
        ).pack(pady=2)
        if os.path.exists(db_path):
            tamanho = os.path.getsize(db_path) / 1024
            ctk.CTkLabel(info_frame, text=f"Tamanho do banco: {tamanho:.1f} KB",
                         font=("Segoe UI", 12), text_color=COR_TEXTO_SECUNDARIO).pack(pady=5)

        if os.path.exists(backup_dir):
            backups = [f for f in os.listdir(backup_dir) if f.endswith('.db')]
            if backups:
                backups.sort(reverse=True)
                ultimo = backups[0]
                data = ultimo.replace('RamaoCortes_Backup_', '').replace('.db', '')
                ctk.CTkLabel(info_frame, text=f"Ultimo backup: {data}",
                             font=("Segoe UI", 12), text_color=COR_VERDE).pack(pady=5)
            else:
                ctk.CTkLabel(info_frame, text="Nenhum backup encontrado",
                             font=("Segoe UI", 12), text_color=COR_TEXTO_DISCRETO).pack(pady=5)

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=20)

        ctk.CTkButton(
            btn_frame,
            text="Escolher pasta",
            fg_color=COR_CARD_ELEVADO,
            width=135,
            command=self.escolher_pasta_backup,
        ).pack(side="left", padx=8)
        ctk.CTkButton(btn_frame, text="Fazer Backup", fg_color=COR_VERDE, width=150,
                      command=self.fazer_backup).pack(side="left", padx=10)

        ctk.CTkButton(btn_frame, text="Restaurar Backup", fg_color=COR_AMARELO, text_color=COR_PRETO,
                      width=150, command=self.restaurar_backup).pack(side="left", padx=10)

        ctk.CTkButton(btn_frame, text="Abrir Pasta Backups", fg_color=COR_AZUL, width=150,
                      command=self.abrir_pasta_backup).pack(side="left", padx=10)

    def build_general_tab(self):
        frame = self.tabview.tab("Geral")
        for widget in frame.winfo_children():
            widget.destroy()

        config_frame = create_card(frame)
        config_frame.pack(fill="x", padx=20, pady=20)

        ctk.CTkLabel(config_frame, text="CONFIGURACOES GERAIS", font=("Segoe UI", 16, "bold"),
                     text_color=COR_TEXTO).pack(pady=15)

        meta_frame = ctk.CTkFrame(config_frame, fg_color="transparent")
        meta_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(meta_frame, text="Meta Mensal (R$):", font=("Segoe UI", 12),
                     text_color=COR_TEXTO_SECUNDARIO, width=150).pack(side="left")

        self.entry_meta = create_entry(meta_frame, width=150, fg_color=COR_FUNDO,
                                       border_color=COR_BORDA)

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT meta_mensal, percentual_sinuca FROM configuracoes WHERE id = 1")
            config = cursor.fetchone()
            conn.close()
            if config:
                self.entry_meta.insert(0, str(config[0]))
            else:
                self.entry_meta.insert(0, "7000.00")
        except:
            self.entry_meta.insert(0, "7000.00")
        self.entry_meta.pack(side="left", padx=10)

        sinuca_frame = ctk.CTkFrame(config_frame, fg_color="transparent")
        sinuca_frame.pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(sinuca_frame, text="Repasse Mesa de Sinuca (%):", font=("Segoe UI", 12),
                     text_color=COR_TEXTO_SECUNDARIO, width=150).pack(side="left")

        self.entry_percentual_sinuca = create_entry(sinuca_frame, width=150, fg_color=COR_FUNDO,
                                                     border_color=COR_BORDA)

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT meta_mensal, percentual_sinuca FROM configuracoes WHERE id = 1")
            config = cursor.fetchone()
            conn.close()
            if config and len(config) > 1:
                self.entry_percentual_sinuca.insert(0, str(config[1]))
            else:
                self.entry_percentual_sinuca.insert(0, "0")
        except:
            self.entry_percentual_sinuca.insert(0, "0")
        self.entry_percentual_sinuca.pack(side="left", padx=10)

        ctk.CTkFrame(config_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=20, pady=10)

        ctk.CTkLabel(config_frame, text="CONFIGURACOES ADICIONAIS", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=20, pady=(5, 10))

        backup_auto_frame = ctk.CTkFrame(config_frame, fg_color="transparent")
        backup_auto_frame.pack(fill="x", padx=20, pady=5)

        self.var_backup_auto = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            backup_auto_frame,
            text="Fazer backup após cada alteração",
            variable=self.var_backup_auto,
            fg_color=COR_VERDE,
            text_color=COR_TEXTO,
            state="disabled",
        ).pack(side="left")

        notif_frame = ctk.CTkFrame(config_frame, fg_color="transparent")
        notif_frame.pack(fill="x", padx=20, pady=5)

        self.var_notificacoes = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(notif_frame, text="Mostrar notificacoes de planos vencendo",
                        variable=self.var_notificacoes, fg_color=COR_VERDE, text_color=COR_TEXTO).pack(side="left")

        info_frame = ctk.CTkFrame(config_frame, fg_color=COR_FUNDO, corner_radius=8,
                                  border_width=1, border_color=COR_BORDA)
        info_frame.pack(fill="x", padx=20, pady=15)

        ctk.CTkLabel(info_frame, text="INFORMACOES DO SISTEMA", font=("Segoe UI", 12, "bold"),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=10)

        ctk.CTkLabel(info_frame, text=f"Versao: 2.0.0", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=2)
        ctk.CTkLabel(info_frame, text=f"Data de criacao: Agosto 2026", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=2)
        ctk.CTkLabel(info_frame, text="Banco de dados: SQLite / SQLCipher", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack(anchor="w", padx=15, pady=2)

    def build_credits_tab(self):
        frame = self.tabview.tab("Creditos")
        for widget in frame.winfo_children():
            widget.destroy()

        creditos_frame = create_card(frame)
        creditos_frame.pack(fill="both", expand=True, padx=20, pady=20)

        logos_frame = ctk.CTkFrame(creditos_frame, fg_color="transparent")
        logos_frame.pack(pady=(20, 10))

        if self.logo_ramao:
            ctk.CTkLabel(logos_frame, image=self.logo_ramao, text="").pack(side="left", padx=30)
        if self.logo_wmr:
            ctk.CTkLabel(logos_frame, image=self.logo_wmr, text="").pack(side="left", padx=30)

        ctk.CTkLabel(creditos_frame, text="CREDITOS DO SISTEMA", font=("Segoe UI", 20, "bold"),
                     text_color=COR_TEXTO).pack(pady=(5, 2))
        ctk.CTkLabel(creditos_frame, text="Ramão Cortes - Sistema de Gestão", font=("Segoe UI", 12),
                     text_color=COR_TEXTO_SECUNDARIO).pack(pady=(0, 15))

        ctk.CTkFrame(creditos_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=50, pady=5)

        ctk.CTkLabel(creditos_frame, text="DESENVOLVIDO POR", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(pady=(10, 2))
        ctk.CTkLabel(creditos_frame, text="WMR - Wellington", font=("Segoe UI", 18, "bold"),
                     text_color=COR_TEXTO).pack(pady=2)
        ctk.CTkLabel(creditos_frame, text="Idealizacao, Gestao e Desenvolvimento", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack()

        ctk.CTkFrame(creditos_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=50, pady=8)

        ctk.CTkLabel(creditos_frame, text="ASSISTENCIA E CODIFICACAO", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(pady=(5, 2))
        ctk.CTkLabel(creditos_frame, text="DeepSeek AI", font=("Segoe UI", 18, "bold"),
                     text_color=COR_AZUL).pack(pady=2)
        ctk.CTkLabel(creditos_frame, text="Assistente de Desenvolvimento", font=("Segoe UI", 11),
                     text_color=COR_TEXTO_SECUNDARIO).pack()

        ctk.CTkFrame(creditos_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=50, pady=8)

        ctk.CTkLabel(creditos_frame, text="TECNOLOGIAS", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(pady=(5, 5))

        tech_frame = ctk.CTkFrame(creditos_frame, fg_color="transparent")
        tech_frame.pack()

        techs = ["Python 3.12", "CustomTkinter", "SQLCipher"]
        for i, tech in enumerate(techs):
            cor = [COR_VERDE, COR_AZUL, COR_AMARELO][i]
            ctk.CTkLabel(tech_frame, text="●", font=("Segoe UI", 12), text_color=cor).pack(side="left", padx=(0, 3))
            ctk.CTkLabel(tech_frame, text=tech, font=("Segoe UI", 11), text_color=COR_TEXTO).pack(side="left", padx=(0, 12))

        ctk.CTkFrame(creditos_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=50, pady=8)

        ctk.CTkLabel(creditos_frame, text="PROJETADO PARA", font=("Segoe UI", 10, "bold"),
                     text_color=COR_TEXTO_TERCIARIO).pack(pady=(5, 2))
        ctk.CTkLabel(creditos_frame, text="Barbearia Ramão Cortes", font=("Segoe UI", 16, "bold"),
                     text_color=COR_VERMELHO).pack(pady=2)

        ctk.CTkFrame(creditos_frame, fg_color=COR_BORDA, height=1).pack(fill="x", padx=50, pady=8)

        ctk.CTkLabel(creditos_frame, text="Versao 2.0.0", font=("Segoe UI", 10),
                     text_color=COR_TEXTO_DISCRETO).pack(pady=2)
        ctk.CTkLabel(creditos_frame, text="© 2026 WMR", font=("Segoe UI", 9),
                     text_color=COR_TEXTO_FRACO).pack(pady=2)

    def fazer_backup(self):
        try:
            make_backup()

            self.show_toast(f"Backup criado com sucesso!", COR_VERDE)
            self.build_backup_tab()

        except Exception as e:
            self.show_toast(f"Erro ao fazer backup: {str(e)}", COR_VERMELHO)

    def escolher_pasta_backup(self):
        directory = filedialog.askdirectory(
            title="Escolha a pasta para os backups",
            initialdir=get_backup_dir(),
            mustexist=True,
        )
        if not directory:
            return
        try:
            set_backup_dir(directory)
            make_backup()
            self.show_toast("Pasta de backup atualizada.", COR_VERDE)
            self.build_backup_tab()
        except (OSError, sqlite3.Error) as error:
            self.show_toast(f"Falha ao atualizar a pasta: {error}", COR_VERMELHO)

    def restaurar_backup(self):
        backup_dir = get_backup_dir()

        if not os.path.exists(backup_dir) or not os.listdir(backup_dir):
            self.show_toast("Nenhum backup encontrado!", COR_VERMELHO)
            return

        arquivo = filedialog.askopenfilename(
            title="Selecione um backup para restaurar",
            initialdir=backup_dir,
            filetypes=[("Arquivos de Backup", "*.db")]
        )

        if not arquivo:
            return

        if not messagebox.askyesno("Restaurar Backup",
                                   "ATENCAO: Isso substituira o banco de dados atual!\n\n"
                                   "Backups antigos serão criptografados em uma cópia; "
                                   "o arquivo original será preservado.\n\n"
                                   "Tem certeza que deseja continuar?"):
            return

        try:
            db_path = get_db_path()
            make_backup()
            restore_path = db_path + ".restore.partial"
            shutil.copyfile(arquivo, restore_path)
            state = database_encryption_state(restore_path)
            if state == "plaintext":
                encrypt_database_file(restore_path, db_manager.DB_PASSWORD)
            elif state == "encrypted":
                validate_encrypted_database(restore_path, db_manager.DB_PASSWORD)
            else:
                raise sqlite3.DatabaseError("O arquivo selecionado está vazio.")
            if os.name != "nt":
                os.chmod(restore_path, 0o600)
            os.replace(restore_path, db_path)

            self.show_toast("Backup restaurado com sucesso!", COR_VERDE)
            self.build_backup_tab()

        except Exception as e:
            if "restore_path" in locals() and os.path.exists(restore_path):
                os.remove(restore_path)
            self.show_toast(f"Erro ao restaurar backup: {str(e)}", COR_VERMELHO)

    def abrir_pasta_backup(self):
        backup_dir = get_backup_dir()

        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)

        try:
            if sys.platform == "win32":
                os.startfile(backup_dir)
            else:
                command = "open" if sys.platform == "darwin" else "xdg-open"
                subprocess.Popen([command, backup_dir])
        except OSError as error:
            self.show_toast(f"Nao foi possivel abrir a pasta: {error}", COR_VERMELHO)

    # ==========================================================
    # SAVE_ALL - SUBSTITUÍDO PELO VERSÃO CORRIGIDA
    # ==========================================================
    def save_all(self):
        """Salva todas as alterações feitas nas configurações"""
        conn = get_connection()
        cursor = conn.cursor()

        try:
            # ==========================================================
            # 1. SALVAR SERVICOS
            # ==========================================================
            for entry in self.service_entries:
                nome = entry['nome'].get().strip()
                try:
                    preco = float(entry['preco'].get().replace(",", "."))
                    duracao = int(entry['duracao'].get())
                except ValueError:
                    self.show_toast(f"Preco invalido para {nome}", COR_VERMELHO)
                    return
                if not nome or preco < 0 or duracao <= 0:
                    self.show_toast(
                        "Informe nome, preço não negativo e duração positiva.",
                        COR_VERMELHO,
                    )
                    return

                ativo = 1 if entry['ativo'].get() else 0

                if entry['novo']:
                    if nome:
                        cursor.execute(
                            'INSERT INTO servicos '
                            '(nome, preco_sugerido, ativo, duracao_min) VALUES (?, ?, ?, ?)',
                            (nome, preco, ativo, duracao),
                        )
                        entry['id'] = cursor.lastrowid
                        entry['novo'] = False
                else:
                    if entry['id']:
                        cursor.execute(
                            'UPDATE servicos SET nome = ?, preco_sugerido = ?, '
                            'ativo = ?, duracao_min = ? WHERE id = ?',
                            (nome, preco, ativo, duracao, entry['id']),
                        )

            # ==========================================================
            # 2. SALVAR BARBEIROS
            # ==========================================================
            for entry in self.barber_entries:
                nome = entry['nome'].get().strip()
                pix = entry['pix'].get().strip()
                ativo = 1 if entry['ativo'].get() else 0

                if entry['novo']:
                    if nome:
                        cursor.execute('INSERT INTO barbeiros (nome, ativo, chave_pix) VALUES (?, ?, ?)',
                                       (nome, ativo, pix))
                        entry['id'] = cursor.lastrowid
                        entry['novo'] = False
                else:
                    if entry['id']:
                        cursor.execute('UPDATE barbeiros SET nome = ?, ativo = ?, chave_pix = ? WHERE id = ?',
                                       (nome, ativo, pix, entry['id']))

            # ==========================================================
            # 3. SALVAR PLANOS
            # ==========================================================
            for entry in self.plans_entries:
                nome = entry['nome'].get().strip()
                try:
                    preco = float(entry['preco'].get().replace(",", "."))
                    usos = int(entry['usos'].get())
                    validade = int(entry['validade'].get())
                except ValueError:
                    self.show_toast(f"Valor invalido para o plano {nome}", COR_VERMELHO)
                    return
                if not nome or preco < 0 or usos <= 0 or validade <= 0:
                    self.show_toast(
                        "Informe nome, preço não negativo, usos e validade positivos.",
                        COR_VERMELHO,
                    )
                    return

                if entry['novo']:
                    if nome:
                        cursor.execute('INSERT INTO planos (nome, preco, qtd_uso, validade_dias) VALUES (?, ?, ?, ?)',
                                       (nome, preco, usos, validade))
                        entry['id'] = cursor.lastrowid
                        entry['novo'] = False
                else:
                    if entry['id']:
                        cursor.execute('UPDATE planos SET nome = ?, preco = ?, qtd_uso = ?, validade_dias = ? WHERE id = ?',
                                       (nome, preco, usos, validade, entry['id']))

            # ==========================================================
            # 4. SALVAR CONFIGURACOES GERAIS
            # ==========================================================
            try:
                meta = float(self.entry_meta.get().replace(",", "."))
                percentual = float(self.entry_percentual_sinuca.get().replace(",", "."))
            except ValueError:
                self.show_toast("Meta ou percentual inválido.", COR_VERMELHO)
                return
            if meta <= 0 or not 0 <= percentual <= 100:
                self.show_toast(
                    "A meta deve ser positiva e o percentual deve ficar entre 0 e 100.",
                    COR_VERMELHO,
                )
                return
            self.meta_mensal = meta

            backup_auto = 1
            notificacoes = 1 if self.var_notificacoes.get() else 0

            cursor.execute(
                """
                UPDATE configuracoes
                SET meta_mensal = ?, percentual_sinuca = ?, backup_auto = ?,
                    notificacoes = ?
                WHERE id = 1
                """,
                (meta, percentual, backup_auto, notificacoes),
            )
            if cursor.rowcount == 0:
                cursor.execute(
                    """
                    INSERT INTO configuracoes
                        (id, meta_mensal, percentual_sinuca, backup_auto, notificacoes)
                    VALUES (1, ?, ?, ?, ?)
                    """,
                    (meta, percentual, backup_auto, notificacoes),
                )

            conn.commit()
            self.show_toast("✅ Configurações salvas com sucesso!", COR_VERDE)

            # ==========================================================
            # RECARREGA AS ABAS
            # ==========================================================
            self.build_services_tab()
            self.build_barbers_tab()
            self.build_plans_tab()

        except Exception as e:
            conn.rollback()
            self.show_toast(f"❌ Erro ao salvar: {str(e)}", COR_VERMELHO)
        finally:
            conn.close()

    def show_toast(self, message, color=COR_VERDE):
        if self.after_id:
            self.after_cancel(self.after_id)
        self.toast_label.configure(text=message, fg_color=color)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.after_id = self.after(4000, self.hide_toast)

    def hide_toast(self):
        self.toast_label.place_forget()
        self.after_id = None

    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
