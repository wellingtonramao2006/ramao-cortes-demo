import tempfile
import unittest
from pathlib import Path

from database import db_manager
from utils import admin_auth


class AdminAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="ramaocortes-auth-")
        self.original_db_path = db_manager.DB_PATH
        self.original_db_password = db_manager.DB_PASSWORD
        db_manager.DB_PATH = str(Path(self.temp_dir.name) / "auth.db")
        db_manager.unlock_database("test-master-password")
        db_manager.init_database()

    def tearDown(self):
        db_manager.DB_PATH = self.original_db_path
        db_manager.DB_PASSWORD = self.original_db_password
        self.temp_dir.cleanup()

    def test_pin_is_salted_and_never_stored_as_plaintext(self):
        self.assertFalse(admin_auth.has_admin_pin())
        with self.assertRaisesRegex(ValueError, "6 a 12 dígitos"):
            admin_auth.set_admin_pin("123")

        admin_auth.set_admin_pin("123456")
        self.assertTrue(admin_auth.verify_admin_pin("123456"))
        self.assertFalse(admin_auth.verify_admin_pin("654321"))
        conn = db_manager.get_connection(auto_backup=False)
        try:
            salt, stored_hash = conn.execute(
                "SELECT admin_pin_salt, admin_pin_hash "
                "FROM configuracoes WHERE id = 1"
            ).fetchone()
        finally:
            conn.close()
        self.assertNotEqual(stored_hash, "123456")
        self.assertEqual(len(bytes.fromhex(salt)), 16)
        with self.assertRaisesRegex(ValueError, "Já existe um PIN"):
            admin_auth.set_admin_pin("654321")

    def test_pin_change_requires_current_pin(self):
        admin_auth.set_admin_pin("123456")
        with self.assertRaisesRegex(ValueError, "PIN atual incorreto"):
            admin_auth.change_admin_pin("000000", "654321")
        admin_auth.change_admin_pin("123456", "654321")
        self.assertFalse(admin_auth.verify_admin_pin("123456"))
        self.assertTrue(admin_auth.verify_admin_pin("654321"))
