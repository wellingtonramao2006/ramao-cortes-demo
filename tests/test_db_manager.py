"""Isolated regression tests for the SQLite data layer.

Every test redirects db_manager.DB_PATH to a temporary database before
initializing the schema. These tests must never open the barbershop database.
"""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from database.sqlite_compat import sqlite3
from datetime import date, datetime, timedelta

from database import db_manager
from utils.backup_utils import make_backup


@contextmanager
def temporary_connection():
    """Close each connection reliably, including on Windows."""
    conn = db_manager.get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class DatabaseManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="ramaocortes-test-")
        self.original_db_path = db_manager.DB_PATH
        self.original_db_password = db_manager.DB_PASSWORD
        db_manager.DB_PATH = str(Path(self.temp_dir.name) / "test.db")
        db_manager.unlock_database("test-master-password")
        db_manager.init_database()

    def tearDown(self):
        db_manager.DB_PATH = self.original_db_path
        db_manager.DB_PASSWORD = self.original_db_password
        self.temp_dir.cleanup()

    def _create_client_with_active_plan(self):
        with temporary_connection() as conn:
            client_id = conn.execute(
                "INSERT INTO clientes (nome) VALUES (?)", ("Cliente de teste",)
            ).lastrowid
            plan_id = conn.execute(
                "INSERT INTO planos (nome, preco, qtd_uso, validade_dias) "
                "VALUES (?, ?, ?, ?)",
                ("Plano de teste", 100.0, 4, 30),
            ).lastrowid
            conn.execute(
                "INSERT INTO clientes_planos "
                "(cliente_id, plano_id, data_contratacao, data_vencimento, "
                "usos_restantes, status) VALUES (?, ?, ?, ?, ?, ?)",
                (client_id, plan_id, "2026-01-01", "2026-01-31", 4, "Ativo"),
            )
        return client_id

    def test_init_creates_core_tables(self):
        with temporary_connection() as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }

        self.assertTrue(
            {"clientes", "atendimentos", "atendimento_servicos", "pagamentos"}
            <= tables
        )

    def test_foreign_keys_are_enforced_on_each_connection(self):
        with temporary_connection() as conn:
            self.assertEqual(
                conn.execute("PRAGMA foreign_keys").fetchone()[0], 1
            )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO atendimentos "
                    "(data, barbeiro_atendeu_id) VALUES (?, ?)",
                    ("2026-01-01", -999),
                )

    def test_backup_uses_the_active_database_location(self):
        backup_path = Path(make_backup())
        self.assertEqual(backup_path.parent, Path(self.temp_dir.name) / "backups")
        self.assertTrue(backup_path.is_file())

    def _next_tuesday(self):
        today = date.today()
        days_until_tuesday = (1 - today.weekday()) % 7 or 7
        return today + timedelta(days=days_until_tuesday)

    def test_create_appointment_saves_client_services_and_duration(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service = conn.execute(
                "SELECT id, duracao_min FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()
        start = datetime.combine(self._next_tuesday(), datetime.strptime("09:00", "%H:%M").time())

        appointment_id = db_manager.create_appointment(
            "Cliente da agenda",
            "11999999999",
            barber_id,
            start.isoformat(sep=" "),
            [service[0]],
            "Primeira visita",
        )

        appointment = db_manager.list_appointments(start.date().isoformat())[0]
        self.assertEqual(appointment[0], appointment_id)
        self.assertEqual(appointment[2], service[1])
        self.assertEqual(appointment[3], "Agendado")
        self.assertEqual(appointment[6], "Cliente da agenda")
        self.assertEqual(appointment[7], "11999999999")
        self.assertEqual(appointment[10], "Corte")

    def test_appointment_checkout_records_payment_and_closes_once(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id, service_price = conn.execute(
                "SELECT id, preco_sugerido FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()
        start = datetime.combine(
            self._next_tuesday(), datetime.strptime("10:00", "%H:%M").time()
        )
        appointment_id = db_manager.create_appointment(
            "Cliente do check-out",
            "11999999999",
            barber_id,
            start.isoformat(sep=" "),
            [service_id],
        )
        with temporary_connection() as conn:
            conn.execute(
                "UPDATE servicos SET preco_sugerido = ? WHERE id = ?",
                (service_price + 10, service_id),
            )

        result = db_manager.complete_appointment(
            appointment_id, service_price, [("PIX", service_price)]
        )
        with temporary_connection() as conn:
            appointment = conn.execute(
                "SELECT status FROM agendamentos WHERE id = ?", (appointment_id,)
            ).fetchone()
            linked_attendance = conn.execute(
                "SELECT id FROM atendimentos WHERE agendamento_id = ?",
                (appointment_id,),
            ).fetchone()
            paid = conn.execute(
                "SELECT SUM(valor) FROM pagamentos WHERE atendimento_id = ?",
                (result["attendance_id"],),
            ).fetchone()[0]
            recorded_service_price = conn.execute(
                "SELECT preco_na_hora FROM atendimento_servicos "
                "WHERE atendimento_id = ?",
                (result["attendance_id"],),
            ).fetchone()[0]

        self.assertEqual(appointment[0], "Concluído")
        self.assertEqual(linked_attendance[0], result["attendance_id"])
        self.assertEqual(paid, service_price)
        self.assertEqual(recorded_service_price, service_price)
        with self.assertRaisesRegex(ValueError, "encerrado"):
            db_manager.complete_appointment(
                appointment_id, service_price, [("PIX", service_price)]
            )

    def test_appointment_rejects_overlapping_barber_slot(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
        start = datetime.combine(self._next_tuesday(), datetime.strptime("09:00", "%H:%M").time())
        args = (barber_id, start.isoformat(sep=" "), [service_id])
        db_manager.create_appointment("Cliente 1", "", args[0], args[1], args[2])

        with self.assertRaisesRegex(ValueError, "já possui"):
            db_manager.create_appointment("Cliente 2", "", args[0], args[1], args[2])

    def test_appointment_rejects_outside_business_hours(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
        start = datetime.combine(self._next_tuesday(), datetime.strptime("21:00", "%H:%M").time())

        with self.assertRaisesRegex(ValueError, "terminar"):
            db_manager.create_appointment(
                "Cliente", "", barber_id, start.isoformat(sep=" "), [service_id]
            )

    def test_paid_attendance_persists_service_and_payment(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]

        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            40.0,
            [("PIX", 40.0)],
        )

        self.assertTrue(success, result)
        attendance_id = result["attendance_id"]
        with temporary_connection() as conn:
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM atendimento_servicos "
                    "WHERE atendimento_id = ?",
                    (attendance_id,),
                ).fetchone()[0],
                1,
            )
            self.assertEqual(
                conn.execute(
                    "SELECT SUM(valor) FROM pagamentos WHERE atendimento_id = ?",
                    (attendance_id,),
                ).fetchone()[0],
                40.0,
            )

    def test_attendance_amount_edit_reconciles_split_payments(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            100.0,
            [("Dinheiro", 60.0), ("PIX", 40.0)],
        )
        self.assertTrue(success, result)

        db_manager.update_attendance_amount(result["attendance_id"], "75.51")

        with temporary_connection() as conn:
            amount = conn.execute(
                "SELECT valor_cobrado_total FROM atendimentos WHERE id = ?",
                (result["attendance_id"],),
            ).fetchone()[0]
            payments = conn.execute(
                "SELECT forma, valor FROM pagamentos WHERE atendimento_id = ? "
                "ORDER BY id",
                (result["attendance_id"],),
            ).fetchall()
            audit_count = conn.execute(
                "SELECT COUNT(*) FROM audit_log WHERE entidade_id = ?",
                (result["attendance_id"],),
            ).fetchone()[0]
        self.assertAlmostEqual(amount, 75.51)
        self.assertEqual([row[0] for row in payments], ["Dinheiro", "PIX"])
        self.assertAlmostEqual(sum(row[1] for row in payments), 75.51)
        self.assertEqual(audit_count, 1)

    def test_attendance_rejects_payment_total_mismatch(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]

        success, error = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            40.0,
            [("PIX", 39.0)],
        )

        self.assertFalse(success)
        self.assertIn("igual ao total", error)
        with temporary_connection() as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM atendimentos").fetchone()[0],
                0,
            )

    def test_attendance_cancellation_preserves_financial_history(self):
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            40.0,
            [("PIX", 40.0)],
        )
        self.assertTrue(success, result)

        db_manager.cancel_attendance(result["attendance_id"], "Lançamento duplicado")

        with temporary_connection() as conn:
            active = conn.execute(
                "SELECT ativo, cancelamento_motivo FROM atendimentos WHERE id = ?",
                (result["attendance_id"],),
            ).fetchone()
            payment_count = conn.execute(
                "SELECT COUNT(*) FROM pagamentos WHERE atendimento_id = ?",
                (result["attendance_id"],),
            ).fetchone()[0]
        self.assertEqual(active, (0, "Lançamento duplicado"))
        self.assertEqual(payment_count, 1)
        with self.assertRaisesRegex(ValueError, "motivo"):
            db_manager.cancel_attendance(result["attendance_id"], "")

    def test_billiards_sale_cancellation_preserves_auditable_record(self):
        success, sale_id = db_manager.registrar_venda_fichas(
            "2026-01-01", 2, 5.0, "Dinheiro"
        )
        self.assertTrue(success)

        db_manager.anular_venda_fichas(sale_id, "Venda duplicada")

        self.assertEqual(
            db_manager.listar_fichas("2026-01-01", "2026-01-01"), []
        )
        self.assertEqual(
            db_manager.calcular_faturamento_sinuca(
                "2026-01-01", "2026-01-01"
            )["bruto"],
            0.0,
        )
        with temporary_connection() as conn:
            row = conn.execute(
                "SELECT ativo, cancelamento_motivo FROM fichas_sinuca "
                "WHERE id = ?",
                (sale_id,),
            ).fetchone()
        self.assertEqual(row, (0, "Venda duplicada"))

    def test_paid_attendance_does_not_consume_plan_implicitly(self):
        client_id = self._create_client_with_active_plan()
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]

        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            40.0,
            [("PIX", 40.0)],
            cliente_id=client_id,
        )

        self.assertTrue(success, result)
        with temporary_connection() as conn:
            uses, status = conn.execute(
                "SELECT usos_restantes, status FROM clientes_planos "
                "WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()

        self.assertEqual(uses, 4)
        self.assertEqual(status, "Ativo")

    def test_plan_consumption_is_atomic_and_decrements_selected_contract_once(self):
        client_id = self._create_client_with_active_plan()
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
            contract_id = conn.execute(
                "SELECT id FROM clientes_planos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]

        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            0.0,
            [],
            cliente_id=client_id,
            contrato_plano_id=contract_id,
        )

        self.assertTrue(success, result)
        self.assertEqual(result["plan_usages_remaining"], 3)
        with temporary_connection() as conn:
            uses, status = conn.execute(
                "SELECT usos_restantes, status FROM clientes_planos WHERE id = ?",
                (contract_id,),
            ).fetchone()
            attendance_count = conn.execute(
                "SELECT COUNT(*) FROM atendimentos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]
        self.assertEqual((uses, status), (3, "Ativo"))
        self.assertEqual(attendance_count, 1)

    def test_cancelling_plan_attendance_restores_use_without_deleting_it(self):
        client_id = self._create_client_with_active_plan()
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
            contract_id = conn.execute(
                "SELECT id FROM clientes_planos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]

        success, result = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            0.0,
            [],
            cliente_id=client_id,
            contrato_plano_id=contract_id,
        )
        self.assertTrue(success, result)
        db_manager.cancel_attendance(result["attendance_id"], "Uso lançado por engano")

        with temporary_connection() as conn:
            uses, status = conn.execute(
                "SELECT usos_restantes, status FROM clientes_planos WHERE id = ?",
                (contract_id,),
            ).fetchone()
            attendance = conn.execute(
                "SELECT ativo, contrato_plano_id FROM atendimentos WHERE id = ?",
                (result["attendance_id"],),
            ).fetchone()
        self.assertEqual(uses, 4)
        self.assertEqual(status, "Expirado")
        self.assertEqual(attendance, (0, contract_id))

    def test_invalid_plan_does_not_create_attendance(self):
        client_id = self._create_client_with_active_plan()
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]

        success, _detail = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            0.0,
            [],
            cliente_id=client_id,
            contrato_plano_id=-999,
        )

        self.assertFalse(success)
        with temporary_connection() as conn:
            attendance_count = conn.execute(
                "SELECT COUNT(*) FROM atendimentos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]
            uses = conn.execute(
                "SELECT usos_restantes FROM clientes_planos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]
        self.assertEqual(attendance_count, 0)
        self.assertEqual(uses, 4)

    def test_plan_update_failure_rolls_back_attendance(self):
        client_id = self._create_client_with_active_plan()
        with temporary_connection() as conn:
            barber_id = conn.execute(
                "SELECT id FROM barbeiros ORDER BY id LIMIT 1"
            ).fetchone()[0]
            service_id = conn.execute(
                "SELECT id FROM servicos ORDER BY id LIMIT 1"
            ).fetchone()[0]
            contract_id = conn.execute(
                "SELECT id FROM clientes_planos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]
            conn.execute('''
                CREATE TRIGGER fail_plan_update
                BEFORE UPDATE OF usos_restantes ON clientes_planos
                BEGIN
                    SELECT RAISE(ABORT, 'simulated plan update failure');
                END
            ''')

        success, _detail = db_manager.register_attendance(
            "2026-01-01 12:00:00",
            barber_id,
            barber_id,
            [service_id],
            0.0,
            [],
            cliente_id=client_id,
            contrato_plano_id=contract_id,
        )

        self.assertFalse(success)
        with temporary_connection() as conn:
            attendance_count = conn.execute(
                "SELECT COUNT(*) FROM atendimentos WHERE cliente_id = ?",
                (client_id,),
            ).fetchone()[0]
            uses = conn.execute(
                "SELECT usos_restantes FROM clientes_planos WHERE id = ?",
                (contract_id,),
            ).fetchone()[0]
        self.assertEqual(attendance_count, 0)
        self.assertEqual(uses, 4)


if __name__ == "__main__":
    unittest.main()
