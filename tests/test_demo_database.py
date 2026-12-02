import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import db_manager
from scripts.criar_banco_teste import (
    TEST_BARBERS,
    TEST_CLIENTS,
    create_test_database,
)


class DemoDatabaseTests(unittest.TestCase):
    def test_database_path_override_is_separate_and_local(self):
        with tempfile.TemporaryDirectory(prefix="ramaocortes-demo-path-") as directory:
            path = Path(directory) / "demo.db"
            with patch.dict(
                "os.environ",
                {
                    "RAMAOCORTES_DB_PATH": str(path),
                    "RAMAOCORTES_BACKUP_DIR": str(Path(directory) / "cloud-backups"),
                },
            ):
                self.assertEqual(Path(db_manager.get_db_path()), path.resolve())
                original_path = db_manager.DB_PATH
                db_manager.DB_PATH = str(path)
                try:
                    self.assertEqual(
                        Path(db_manager.get_backup_dir()),
                        path.parent / "backups",
                    )
                finally:
                    db_manager.DB_PATH = original_path

    def test_refuses_to_use_the_active_application_database(self):
        with self.assertRaisesRegex(ValueError, "banco ativo"):
            create_test_database(db_manager.DB_PATH)

    def test_creates_fictional_records_without_touching_live_database(self):
        with tempfile.TemporaryDirectory(prefix="ramaocortes-demo-") as directory:
            database_path = Path(directory) / "ramao_teste.db"
            create_test_database(database_path)

            conn = sqlite3.connect(database_path)
            try:
                barbers = conn.execute(
                    "SELECT nome FROM barbeiros WHERE nome LIKE 'Barbeiro Teste %'"
                ).fetchall()
                clients = conn.execute(
                    "SELECT nome, telefone FROM clientes "
                    "WHERE nome LIKE 'Cliente Teste %'"
                ).fetchall()
            finally:
                conn.close()

            self.assertEqual({row[0] for row in barbers}, set(TEST_BARBERS))
            self.assertEqual(
                {row[0] for row in clients},
                set(TEST_CLIENTS),
            )
            self.assertTrue(all(row[1] is None for row in clients))

            create_test_database(database_path)
            conn = sqlite3.connect(database_path)
            try:
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM barbeiros "
                        "WHERE nome LIKE 'Barbeiro Teste %'"
                    ).fetchone()[0],
                    3,
                )
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM clientes "
                        "WHERE nome LIKE 'Cliente Teste %'"
                    ).fetchone()[0],
                    10,
                )
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM atendimentos "
                        "WHERE observacao LIKE '[DEMO:%'"
                    ).fetchone()[0],
                    6,
                )
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM agendamentos "
                        "WHERE observacao LIKE '[DEMO:%'"
                    ).fetchone()[0],
                    3,
                )
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM pendentes "
                        "WHERE descricao LIKE '[DEMO:%'"
                    ).fetchone()[0],
                    3,
                )
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM planos WHERE nome LIKE 'Plano Teste %'"
                    ).fetchone()[0],
                    2,
                )
                self.assertEqual(
                    conn.execute(
                        """
                        SELECT COUNT(*) FROM atendimentos a
                        WHERE a.observacao LIKE '[DEMO:%'
                          AND ABS(a.valor_cobrado_total - COALESCE(
                              (SELECT SUM(p.valor) FROM pagamentos p
                               WHERE p.atendimento_id = a.id), 0
                          )) > 0.001
                        """
                    ).fetchone()[0],
                    0,
                )
                self.assertEqual(
                    conn.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
            finally:
                conn.close()
