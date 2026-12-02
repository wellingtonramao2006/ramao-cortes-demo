"""Local administrator PIN storage and verification."""

import hashlib
import hmac
import secrets

from database.db_manager import get_connection


PIN_ITERATIONS = 310_000
PIN_MIN_LENGTH = 6
PIN_MAX_LENGTH = 12


def _validate_pin(pin):
    if (
        not isinstance(pin, str)
        or not pin.isascii()
        or not pin.isdigit()
        or not PIN_MIN_LENGTH <= len(pin) <= PIN_MAX_LENGTH
    ):
        raise ValueError("O PIN deve conter de 6 a 12 dígitos.")


def has_admin_pin():
    conn = get_connection(auto_backup=False)
    try:
        row = conn.execute(
            "SELECT admin_pin_hash FROM configuracoes WHERE id = 1"
        ).fetchone()
        return bool(row and row[0])
    finally:
        conn.close()


def _write_admin_pin(pin, allow_replace):
    _validate_pin(pin)
    salt = secrets.token_bytes(16)
    pin_hash = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, PIN_ITERATIONS
    )
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT admin_pin_hash FROM configuracoes WHERE id = 1"
        ).fetchone()
        if existing and existing[0] and not allow_replace:
            raise ValueError("Já existe um PIN. Use a opção de alteração de PIN.")
        conn.execute(
            "UPDATE configuracoes SET admin_pin_salt = ?, admin_pin_hash = ?, "
            "admin_pin_iterations = ? WHERE id = 1",
            (salt.hex(), pin_hash.hex(), PIN_ITERATIONS),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def set_admin_pin(pin):
    _write_admin_pin(pin, allow_replace=False)


def change_admin_pin(current_pin, new_pin):
    _validate_pin(new_pin)
    if not verify_admin_pin(current_pin):
        raise ValueError("PIN atual incorreto.")
    _write_admin_pin(new_pin, allow_replace=True)


def verify_admin_pin(pin):
    if not isinstance(pin, str) or not pin.isascii() or not pin.isdigit():
        return False
    conn = get_connection(auto_backup=False)
    try:
        row = conn.execute(
            "SELECT admin_pin_salt, admin_pin_hash, admin_pin_iterations "
            "FROM configuracoes WHERE id = 1"
        ).fetchone()
    finally:
        conn.close()
    if not row or not row[0] or not row[1]:
        return False
    try:
        salt = bytes.fromhex(row[0])
        expected = bytes.fromhex(row[1])
        iterations = int(row[2])
    except (TypeError, ValueError):
        return False
    if iterations < 100_000 or iterations > 2_000_000 or len(salt) < 16:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)
