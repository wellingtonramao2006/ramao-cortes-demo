"""Employee account management and PIN authentication."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from database.db_manager import get_connection
from utils.user_session import UserSession, require_role


PIN_ITERATIONS = 310_000
LOCKOUT_MINUTES = 15
MAX_FAILED_ATTEMPTS = 5


def _validate_pin(pin):
    if (
        not isinstance(pin, str)
        or not pin.isascii()
        or not pin.isdigit()
        or not 6 <= len(pin) <= 12
    ):
        raise ValueError("O PIN deve conter de 6 a 12 dígitos.")


def _hash_pin(pin, salt, iterations=PIN_ITERATIONS):
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), bytes.fromhex(salt), iterations
    ).hex()


def list_active_employees():
    conn = get_connection(auto_backup=False)
    try:
        return conn.execute(
            """SELECT f.id, f.nome, f.perfil, f.barbeiro_id
               FROM funcionarios f
               LEFT JOIN barbeiros b ON b.id = f.barbeiro_id
               WHERE f.ativo = 1
                 AND (f.perfil = 'recepcao' OR b.ativo = 1)
               ORDER BY f.nome COLLATE NOCASE"""
        ).fetchall()
    finally:
        conn.close()


def list_employees():
    require_role("admin")
    conn = get_connection(auto_backup=False)
    try:
        return conn.execute(
            """SELECT f.id, f.nome, f.perfil, f.barbeiro_id, b.nome, f.ativo
               FROM funcionarios f
               LEFT JOIN barbeiros b ON b.id = f.barbeiro_id
               ORDER BY f.ativo DESC, f.nome COLLATE NOCASE"""
        ).fetchall()
    finally:
        conn.close()


def create_employee(name, role, pin, barber_id=None):
    require_role("admin")
    normalized_name = (name or "").strip()
    _validate_pin(pin)
    if not normalized_name:
        raise ValueError("Informe o nome do funcionário.")
    if role not in ("recepcao", "barbeiro"):
        raise ValueError("Selecione um perfil válido.")
    if role == "barbeiro" and barber_id is None:
        raise ValueError("Selecione o barbeiro vinculado ao perfil.")
    if role == "recepcao" and barber_id is not None:
        raise ValueError("O perfil de recepção não deve ter barbeiro vinculado.")

    salt = secrets.token_hex(16)
    conn = get_connection()
    try:
        if barber_id is not None and not conn.execute(
            "SELECT 1 FROM barbeiros WHERE id = ? AND ativo = 1", (barber_id,)
        ).fetchone():
            raise ValueError("O barbeiro selecionado não está ativo.")
        cursor = conn.execute(
            """INSERT INTO funcionarios
               (nome, perfil, barbeiro_id, pin_salt, pin_hash, pin_iterations, criado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                normalized_name,
                role,
                barber_id,
                salt,
                _hash_pin(pin, salt),
                PIN_ITERATIONS,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.execute(
            "INSERT INTO audit_log "
            "(evento, entidade, entidade_id, detalhe, criado_em) "
            "VALUES ('criacao', 'funcionario', ?, ?, ?)",
            (cursor.lastrowid, f"Perfil {role} criado.", datetime.now().isoformat()),
        )
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def deactivate_employee(employee_id):
    require_role("admin")
    conn = get_connection()
    try:
        cursor = conn.execute(
            "UPDATE funcionarios SET ativo = 0 WHERE id = ? AND ativo = 1",
            (employee_id,),
        )
        if cursor.rowcount != 1:
            raise ValueError("O funcionário não existe ou já está inativo.")
        conn.execute(
            "INSERT INTO audit_log "
            "(evento, entidade, entidade_id, detalhe, criado_em) "
            "VALUES ('inativacao', 'funcionario', ?, 'Conta inativada.', ?)",
            (employee_id, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def authenticate_employee(employee_id, pin):
    if not isinstance(pin, str):
        pin = ""
    conn = get_connection()
    try:
        employee = conn.execute(
            """SELECT f.id, f.nome, f.perfil, f.barbeiro_id, f.pin_salt,
                      f.pin_hash, f.pin_iterations, f.tentativas_falhas,
                      f.bloqueado_ate
               FROM funcionarios f
                  LEFT JOIN barbeiros b ON b.id = f.barbeiro_id
                  WHERE f.id = ? AND f.ativo = 1
                    AND (f.perfil = 'recepcao' OR b.ativo = 1)""",
            (employee_id,),
        ).fetchone()
        if not employee:
            raise ValueError("Funcionário ou PIN inválido.")
        (
            account_id, name, role, barber_id, salt, expected_hash,
            iterations, failures, locked_until,
        ) = employee
        now = datetime.now()
        if locked_until and datetime.fromisoformat(locked_until) > now:
            raise ValueError("A conta está temporariamente bloqueada. Tente mais tarde.")
        valid = hmac.compare_digest(
            _hash_pin(pin, salt, iterations), expected_hash
        )
        if not valid:
            failures += 1
            lock_time = (
                (now + timedelta(minutes=LOCKOUT_MINUTES)).isoformat(timespec="seconds")
                if failures >= MAX_FAILED_ATTEMPTS
                else None
            )
            conn.execute(
                "UPDATE funcionarios SET tentativas_falhas = ?, bloqueado_ate = ? "
                "WHERE id = ?",
                (failures, lock_time, account_id),
            )
            conn.commit()
            if lock_time:
                raise ValueError("Muitas tentativas. A conta ficará bloqueada por 15 minutos.")
            raise ValueError("Funcionário ou PIN inválido.")
        conn.execute(
            "UPDATE funcionarios SET tentativas_falhas = 0, bloqueado_ate = NULL "
            "WHERE id = ?",
            (account_id,),
        )
        conn.commit()
        return UserSession(name, role, account_id, barber_id)
    finally:
        conn.close()
