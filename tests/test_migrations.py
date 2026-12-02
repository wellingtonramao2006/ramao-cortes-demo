import unittest

from database.migrations import LATEST_SCHEMA_VERSION, migrate
from database.sqlite_compat import sqlite3


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")

    def tearDown(self):
        self.conn.close()

    def test_reconciles_user_version_with_applied_migration_records(self):
        migrate(self.conn)
        self.conn.execute("PRAGMA user_version = 0")
        self.conn.commit()

        migrate(self.conn)

        self.assertEqual(
            self.conn.execute("PRAGMA user_version").fetchone()[0],
            LATEST_SCHEMA_VERSION,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall(),
            [(version,) for version in range(1, LATEST_SCHEMA_VERSION + 1)],
        )

    def test_rejects_incomplete_migration_history(self):
        self.conn.execute(
            "CREATE TABLE schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        self.conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (2, 'test')"
        )
        self.conn.commit()

        with self.assertRaisesRegex(RuntimeError, "histórico de migrations está incompleto"):
            migrate(self.conn)
