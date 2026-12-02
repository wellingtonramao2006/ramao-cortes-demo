import customtkinter as ctk
import logging
import os
import sys
import ctypes
from tkinter import messagebox, simpledialog

from database.sqlite_compat import sqlite3

from database.db_manager import (
    DB_PATH,
    get_backup_error,
    init_database,
)
from screens.home_screen import HomeScreen
from screens.theme import COR_FUNDO
from utils.backup_utils import make_backup
from utils.employee_auth import authenticate_employee, list_active_employees
from utils.user_session import UserSession, can_access_screen, set_current_user
from utils.admin_auth import verify_admin_pin
from utils.admin_auth import has_admin_pin


logging.basicConfig(
    filename=os.path.join(os.path.dirname(DB_PATH), "ramaocortes.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# ==========================================================
# CONFIGURAR DPI
# ==========================================================
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

# ==========================================================
# CONFIGURAR CUSTOMTKINTER (SEM ESCALA FIXA)
# ==========================================================
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

# ==========================================================
# ÍCONE DA BARRA DE TAREFAS
# ==========================================================
if sys.platform == "win32":
    try:
        myappid = "RamaoCortes.App.1"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except:
        pass

# ==========================================================
# APLICAÇÃO PRINCIPAL
# ==========================================================
class RamaoApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Ramão Cortes - Sistema de Gestão")
        self.geometry("1200x850")
        self.minsize(1000, 700)
        self.configure(fg_color=COR_FUNDO)
        self.protocol("WM_DELETE_WINDOW", self.close_app)
        
        self.withdraw()
        self.current_screen = None

    def start(self, current_user):
        set_current_user(current_user)
        self.show_screen(HomeScreen)
        self.deiconify()
        try:
            make_backup()
        except (OSError, sqlite3.Error) as error:
            logging.exception("Não foi possível gerar o backup inicial.")
            messagebox.showwarning(
                "Backup não realizado",
                f"O banco foi inicializado, mas o backup falhou:\n{error}",
                parent=self,
            )
        self.after(1200, self._check_backup_status)
        self.after(1000, self._warn_if_onedrive_missing)

    def show_screen(self, screen_class, **screen_options):
        screen_key = getattr(screen_class, "SCREEN_KEY", None)
        if screen_key and not can_access_screen(screen_key):
            messagebox.showerror(
                "Acesso restrito",
                "Seu perfil não tem acesso a esta função.",
                parent=self,
            )
            return
        if self.current_screen is not None:
            self.current_screen.destroy()
        self.current_screen = screen_class(self, **screen_options)
        self.current_screen.pack(fill="both", expand=True)

    def _check_backup_status(self):
        error = get_backup_error()
        if error:
            messagebox.showwarning(
                "Backup na nuvem falhou",
                "A alteração foi salva no computador, mas não foi possível "
                f"criar a cópia de segurança:\n{error}",
                parent=self,
            )
        if self.winfo_exists():
            self.after(1200, self._check_backup_status)

    def _warn_if_onedrive_missing(self):
        if os.environ.get("RAMAOCORTES_DB_PATH"):
            return
        has_onedrive = any(
            os.path.isdir(os.environ.get(key, ""))
            for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
        ) or os.path.isdir(os.path.join(os.path.expanduser("~"), "OneDrive"))
        has_custom_folder = bool(
            os.environ.get("RAMAOCORTES_BACKUP_DIR")
            and os.path.isdir(os.environ["RAMAOCORTES_BACKUP_DIR"])
        )
        if not has_onedrive and not has_custom_folder:
            messagebox.showwarning(
                "OneDrive não detectado",
                "Os backups estão sendo gravados no computador. Entre no "
                "OneDrive ou configure RAMAOCORTES_BACKUP_DIR para ativar a "
                "cópia na nuvem.",
                parent=self,
            )

    def close_app(self):
        try:
            make_backup()
        except (OSError, sqlite3.Error) as error:
            logging.exception("Não foi possível gerar o backup ao fechar.")
            messagebox.showwarning(
                "Backup não realizado",
                f"O aplicativo será fechado; o último backup falhou:\n{error}",
                parent=self,
            )
        from database.db_manager import lock_database

        lock_database()
        self.destroy()


def _request_master_password(parent):
    from database import db_manager

    failed_attempts = 0
    while True:
        state = db_manager.database_encryption_state()
        if state == "encrypted":
            password = simpledialog.askstring(
                "Desbloquear Ramaão Cortes",
                "Digite a senha mestra do banco:",
                show="*",
                parent=parent,
            )
        else:
            title = "Criptografar banco existente" if state == "plaintext" else "Criar banco seguro"
            password = simpledialog.askstring(
                title,
                "Crie uma senha mestra com pelo menos 12 caracteres. "
                "Ela não poderá ser recuperada:"
                if state == "new"
                else "Crie uma senha mestra para criptografar o banco atual. "
                "Ela não poderá ser recuperada:",
                show="*",
                parent=parent,
            )
        if password is None:
            return False
        if state != "encrypted":
            if len(password) < 12:
                messagebox.showerror(
                    "Senha muito curta",
                    "A senha mestra deve ter pelo menos 12 caracteres.",
                    parent=parent,
                )
                continue
            confirmation = simpledialog.askstring(
                "Confirmar senha mestra",
                "Digite novamente a senha mestra:",
                show="*",
                parent=parent,
            )
            if confirmation is None:
                return False
            if password != confirmation:
                messagebox.showerror(
                    "Senhas diferentes",
                    "As senhas não coincidem.",
                    parent=parent,
                )
                continue
        try:
            db_manager.unlock_database(password)
            return True
        except (OSError, sqlite3.DatabaseError, ValueError) as error:
            failed_attempts += 1
            logging.exception("Não foi possível desbloquear ou criptografar o banco.")
            if failed_attempts >= 5:
                messagebox.showerror(
                    "Acesso bloqueado",
                    "O banco não foi desbloqueado após 5 tentativas. O aplicativo será fechado.",
                    parent=parent,
                )
                return False
            messagebox.showerror(
                "Não foi possível desbloquear",
                "A senha pode estar incorreta ou o banco pode estar danificado.\n"
                f"Detalhes: {error}",
                parent=parent,
            )


def _authenticate_user(parent):
    employees = list_active_employees()
    if not employees:
        if not has_admin_pin():
            return UserSession("Administrador", "admin")
        failed_admin_attempts = 0
        while True:
            pin = simpledialog.askstring(
                "Acesso de administrador",
                "Digite o PIN do administrador:",
                show="*",
                parent=parent,
            )
            if pin is None:
                return None
            if verify_admin_pin(pin):
                return UserSession("Administrador", "admin")
            failed_admin_attempts += 1
            if failed_admin_attempts >= 5:
                messagebox.showerror(
                    "Acesso bloqueado",
                    "O aplicativo será fechado após 5 tentativas inválidas.",
                    parent=parent,
                )
                return None
            messagebox.showerror(
                "Acesso negado", "PIN do administrador incorreto.", parent=parent
            )

    failed_admin_attempts = 0
    while True:
        name = simpledialog.askstring(
            "Acesso de funcionário",
            "Digite seu nome de usuário (ou Administrador):",
            parent=parent,
        )
        if name is None:
            return None
        if name.strip().casefold() == "administrador":
            pin = simpledialog.askstring(
                "Acesso de administrador",
                "Digite o PIN do administrador:",
                show="*",
                parent=parent,
            )
            if pin is None:
                return None
            if verify_admin_pin(pin):
                return UserSession("Administrador", "admin")
            failed_admin_attempts += 1
            if failed_admin_attempts >= 5:
                messagebox.showerror(
                    "Acesso bloqueado",
                    "O aplicativo será fechado após 5 tentativas inválidas.",
                    parent=parent,
                )
                return None
            messagebox.showerror(
                "Acesso negado", "PIN do administrador incorreto.", parent=parent
            )
            continue
        employee = next(
            (
                item for item in employees
                if item[1].casefold() == name.strip().casefold()
            ),
            None,
        )
        if employee is None:
            messagebox.showerror(
                "Acesso negado", "Funcionário ou PIN inválido.", parent=parent
            )
            continue
        pin = simpledialog.askstring(
            "Acesso de funcionário",
            f"Digite o PIN de {employee[1]}:",
            show="*",
            parent=parent,
        )
        if pin is None:
            return None
        try:
            return authenticate_employee(employee[0], pin)
        except ValueError as error:
            messagebox.showerror("Acesso negado", str(error), parent=parent)


if __name__ == "__main__":
    app = RamaoApp()
    from database import db_manager

    demo_mode = (
        db_manager.is_demo_database()
        and db_manager.database_encryption_state() == "plaintext"
    )
    if demo_mode:
        db_manager.unlock_demo_database()
    if demo_mode or _request_master_password(app):
        try:
            init_database()
            current_user = _authenticate_user(app)
            if current_user is not None:
                app.start(current_user)
                app.mainloop()
            else:
                db_manager.lock_database()
                app.destroy()
        except Exception as error:
            logging.exception("Falha ao iniciar o Ramao Cortes.")
            messagebox.showerror(
                "Falha na inicialização",
                f"O aplicativo não pôde iniciar:\n{error}",
                parent=app,
            )
            db_manager.lock_database()
            app.destroy()
    else:
        app.destroy()