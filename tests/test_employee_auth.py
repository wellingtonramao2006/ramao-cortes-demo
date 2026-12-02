import tempfile
import unittest
from datetime import datetime, time, timedelta
from pathlib import Path

from database import db_manager
from utils.employee_auth import (
    authenticate_employee,
    create_employee,
    deactivate_employee,
    list_active_employees,
)
from utils.user_session import (
    UserSession,
    can_access_screen,
    get_current_user,
    set_current_user,
)


class EmployeeAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="ramaocortes-employee-")
        self.original_db_path = db_manager.DB_PATH
        self.original_db_password = db_manager.DB_PASSWORD
        self.original_user = get_current_user()
        db_manager.DB_PATH = str(Path(self.temp_dir.name) / "employees.db")
        db_manager.unlock_database("employee-tests-master")
        db_manager.init_database()
        set_current_user(UserSession("Administrador", "admin"))
        conn = db_manager.get_connection(auto_backup=False)
        try:
            conn.executemany(
                "INSERT INTO barbeiros (nome, ativo) VALUES (?, 1)",
                [("Barbeiro Teste 2",), ("Barbeiro Teste 3",)],
            )
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        set_current_user(self.original_user)
        db_manager.DB_PATH = self.original_db_path
        db_manager.DB_PASSWORD = self.original_db_password
        self.temp_dir.cleanup()

    def _barber_ids(self):
        conn = db_manager.get_connection(auto_backup=False)
        try:
            return [
                row[0]
                for row in conn.execute(
                    "SELECT id FROM barbeiros ORDER BY id LIMIT 2"
                )
            ]
        finally:
            conn.close()

    def test_employee_pin_auth_and_deactivation(self):
        employee_id = create_employee("Recepção Teste", "recepcao", "123456")
        self.assertEqual(len(list_active_employees()), 1)
        user = authenticate_employee(employee_id, "123456")
        self.assertEqual((user.name, user.role), ("Recepção Teste", "recepcao"))
        set_current_user(user)
        self.assertTrue(can_access_screen("clientes"))
        self.assertFalse(can_access_screen("dashboard"))
        with self.assertRaises(PermissionError):
            create_employee("Sem permissão", "recepcao", "456789")

        set_current_user(UserSession("Administrador", "admin"))
        deactivate_employee(employee_id)
        self.assertEqual(list_active_employees(), [])
        with self.assertRaisesRegex(ValueError, "inválido"):
            authenticate_employee(employee_id, "123456")

    def test_employee_login_locks_after_repeated_invalid_pins(self):
        employee_id = create_employee("Barbeiro Teste", "barbeiro", "654321", self._barber_ids()[0])
        for _ in range(5):
            with self.assertRaises(ValueError):
                authenticate_employee(employee_id, "000000")
        with self.assertRaisesRegex(ValueError, "bloqueada"):
            authenticate_employee(employee_id, "654321")

    def test_barber_profile_cannot_view_or_change_another_barbers_schedule(self):
        first_barber, second_barber = self._barber_ids()
        employee_id = create_employee(
            "Barbeiro de teste", "barbeiro", "654321", first_barber
        )
        set_current_user(authenticate_employee(employee_id, "654321"))
        with self.assertRaisesRegex(PermissionError, "própria agenda"):
            db_manager.create_appointment(
                "Cliente", "", second_barber,
                (datetime.now() + timedelta(days=2)).replace(
                    hour=10, minute=0, second=0, microsecond=0
                ).isoformat(sep=" "),
                [1],
            )

        set_current_user(UserSession("Administrador", "admin"))
        conn = db_manager.get_connection(auto_backup=False)
        try:
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
        finally:
            conn.close()
        next_tuesday = datetime.now().date() + timedelta(
            days=(1 - datetime.now().weekday()) % 7 or 7
        )
        start = datetime.combine(next_tuesday, time(10, 0))
        db_manager.create_appointment(
            "Cliente agenda própria", "", first_barber,
            start.isoformat(sep=" "), [service_id],
        )
        db_manager.create_appointment(
            "Cliente outra agenda", "", second_barber,
            (start + timedelta(hours=1)).isoformat(sep=" "), [service_id],
        )
        set_current_user(authenticate_employee(employee_id, "654321"))
        self.assertFalse(can_access_screen("fechamento"))
        appointments = db_manager.list_appointments(next_tuesday.isoformat())
        self.assertTrue(all(row[8] == first_barber for row in appointments))
        self.assertEqual(len(appointments), 1)
