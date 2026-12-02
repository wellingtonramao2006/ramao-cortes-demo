import os
import tempfile
import unittest
from pathlib import Path

from database import db_manager
from database.migrations import LATEST_SCHEMA_VERSION, migrate
from database.sqlite_compat import sqlite3
from utils.backup_utils import make_backup


class DatabaseSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="ramaocortes-security-")
        self.original_db_path = db_manager.DB_PATH
        self.original_db_password = db_manager.DB_PASSWORD
        db_manager.DB_PATH = str(Path(self.temp_dir.name) / "secure.db")
        db_manager.DB_PASSWORD = None

    def tearDown(self):
        db_manager.DB_PATH = self.original_db_path
        db_manager.DB_PASSWORD = self.original_db_password
        self.temp_dir.cleanup()

    def test_new_database_is_encrypted_and_rejects_wrong_password(self):
        with self.assertRaisesRegex(ValueError, "12 caracteres"):
            db_manager.unlock_database("curta")
        db_manager.unlock_database("master'password-123")
        db_manager.init_database()

        with open(db_manager.DB_PATH, "rb") as database_file:
            self.assertNotEqual(database_file.read(16), b"SQLite format 3\x00")
        unkeyed = sqlite3.connect(db_manager.DB_PATH)
        try:
            with self.assertRaises(sqlite3.DatabaseError):
                unkeyed.execute("SELECT * FROM clientes").fetchall()
        finally:
            unkeyed.close()
        with self.assertRaises(sqlite3.DatabaseError):
            db_manager.unlock_database("incorrect-password")

        conn = db_manager.open_database(password="master'password-123")
        try:
            self.assertEqual(
                conn.execute("PRAGMA integrity_check").fetchone()[0], "ok"
            )
        finally:
            conn.close()

    def test_existing_plaintext_database_is_migrated_without_data_loss(self):
        conn = sqlite3.connect(db_manager.DB_PATH)
        migrate(conn)
        conn.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        conn.execute("INSERT INTO sample VALUES ('preserved')")
        conn.commit()
        conn.close()

        db_manager.unlock_database("migration-password-123")
        db_manager.init_database()

        conn = db_manager.open_database()
        try:
            self.assertEqual(
                conn.execute("SELECT value FROM sample").fetchone()[0], "preserved"
            )
            self.assertEqual(
                conn.execute("PRAGMA user_version").fetchone()[0],
                LATEST_SCHEMA_VERSION,
            )
        finally:
            conn.close()
        with open(db_manager.DB_PATH, "rb") as database_file:
            self.assertNotEqual(database_file.read(16), b"SQLite format 3\x00")

    def test_backup_is_encrypted_with_the_master_password(self):
        db_manager.unlock_database("backup-password-123")
        db_manager.init_database()

        backup_path = make_backup()

        with open(backup_path, "rb") as backup_file:
            self.assertNotEqual(backup_file.read(16), b"SQLite format 3\x00")
        conn = db_manager.open_database(backup_path)
        try:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            conn.close()
