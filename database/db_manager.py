from database.sqlite_compat import sqlite3
import os
import sys
import logging
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

logger = logging.getLogger(__name__)
LAST_BACKUP_ERROR = None

# ==========================================================
# FUNÇÃO PARA PEGAR O CAMINHO CORRETO DO BANCO DE DADOS
# ==========================================================
def _legacy_get_db_path():
    """
    Retorna o caminho onde o banco de dados deve ser salvo.
    - Se for .exe: salva na pasta database/ junto do executável
    - Se for .py: salva na pasta database/ do projeto
    """
    if getattr(sys, 'frozen', False):
        # Rodando como .exe - salva na pasta database/ do executável
        base_dir = os.path.dirname(sys.executable)
    else:
        # Rodando como .py - salva na pasta database/ do projeto
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Cria a pasta database se não existir
    db_dir = os.path.join(base_dir, 'database')
    if not os.path.exists(db_dir):
        os.makedirs(db_dir)
    
    db_path = os.path.join(db_dir, 'ramao.db')
    return db_path


def get_db_path():
    """Return a writable, per-user database path on Windows and Linux."""
    configured_path = os.environ.get("RAMAOCORTES_DB_PATH")
    if configured_path:
        db_path = Path(configured_path).expanduser().resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(db_path.parent, 0o700)
        return str(db_path)

    if sys.platform == "win32":
        base_dir = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base_dir = Path.home() / "Library" / "Application Support"
    else:
        base_dir = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))

    db_dir = base_dir / "RamaoCortes"
    db_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(db_dir, 0o700)
    return str(db_dir / "ramao.db")

# ==========================================================
# CAMINHO DO BANCO DE DADOS
# ==========================================================
DB_PATH = get_db_path()
DB_PASSWORD = None


def is_demo_database(path=None):
    demo_path = Path(__file__).resolve().parents[1] / "database" / "ramao_teste.db"
    return (
        os.environ.get("RAMAOCORTES_DEMO_MODE") == "1"
        and Path(path or DB_PATH).expanduser().resolve() == demo_path.resolve()
    )


def unlock_demo_database():
    """Allow plaintext access only to the separate, fictional sample database."""
    global DB_PASSWORD
    if not is_demo_database() or database_encryption_state() != "plaintext":
        raise RuntimeError("O modo de demonstração só pode abrir a base fictícia local.")
    DB_PASSWORD = None


def _apply_key(conn, password):
    if password:
        escaped = password.replace("'", "''")
        conn.execute(f"PRAGMA key = '{escaped}'")
        conn.execute("PRAGMA cipher_memory_security = ON")


def open_database(path=None, password=None, auto_backup=False, allow_plaintext=False):
    """Open a database using the current master password unless one is supplied."""
    database_path = str(path or DB_PATH)
    key = DB_PASSWORD if password is None else password
    if not key and not allow_plaintext and not is_demo_database(database_path):
        raise RuntimeError("Desbloqueie o banco de dados antes de usar o aplicativo.")
    conn = sqlite3.connect(database_path, factory=_AppConnection)
    try:
        _apply_key(conn, key)
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        conn.auto_backup = auto_backup
        return conn
    except Exception:
        conn.close()
        raise


def validate_encrypted_database(path, password):
    conn = open_database(path, password=password)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise sqlite3.DatabaseError(f"Banco de dados inválido: {result}")
    finally:
        conn.close()


def database_encryption_state(path=None):
    """Return whether the configured database is new, plaintext, or encrypted."""
    path = Path(path or DB_PATH)
    if not path.exists() or path.stat().st_size == 0:
        return "new"
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        return "plaintext"
    except sqlite3.DatabaseError:
        return "encrypted"
    finally:
        conn.close()


def encrypt_database_file(path, password):
    fd, temporary_path = tempfile.mkstemp(
        prefix=f".{Path(path).name}.", suffix=".encrypted", dir=str(Path(path).parent)
    )
    os.close(fd)
    source = None
    try:
        source = sqlite3.connect(path)
        source.execute("SELECT count(*) FROM sqlite_master").fetchone()
        source.execute(
            "ATTACH DATABASE ? AS encrypted KEY ?", (temporary_path, password)
        )
        source.execute("SELECT sqlcipher_export('encrypted')").fetchone()
        source.execute("DETACH DATABASE encrypted")
        source.close()
        source = None
        validate_encrypted_database(temporary_path, password)
        os.replace(temporary_path, path)
    except Exception:
        if source is not None:
            source.close()
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise


def unlock_database(password):
    """Set the in-memory key, converting an existing plaintext database once."""
    global DB_PASSWORD
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("A senha mestra deve ter pelo menos 12 caracteres.")
    DB_PASSWORD = None
    state = database_encryption_state()
    if state == "plaintext":
        encrypt_database_file(DB_PATH, password)
    elif state == "encrypted":
        validate_encrypted_database(DB_PATH, password)
    DB_PASSWORD = password
    if state == "new":
        conn = get_connection(auto_backup=False)
        conn.close()


def lock_database():
    """Forget the master password held in process memory."""
    global DB_PASSWORD
    DB_PASSWORD = None


def get_backup_dir():
    """Prefer a OneDrive sync folder; otherwise keep backups beside the database."""
    if os.environ.get("RAMAOCORTES_DB_PATH"):
        return str(Path(DB_PATH).resolve().parent / "backups")
    configured = os.environ.get("RAMAOCORTES_BACKUP_DIR")
    if configured:
        return str(Path(configured).expanduser())
    if os.path.isfile(DB_PATH):
        conn = get_connection(auto_backup=False)
        try:
            columns = {
                row[1] for row in conn.execute('PRAGMA table_info("configuracoes")')
            }
            if "backup_dir" in columns:
                row = conn.execute(
                    "SELECT backup_dir FROM configuracoes WHERE id = 1"
                ).fetchone()
                if row and row[0]:
                    return str(Path(row[0]).expanduser())
        finally:
            conn.close()
    if Path(DB_PATH).resolve() != Path(get_db_path()).resolve():
        return str(Path(DB_PATH).resolve().parent / "backups")

    onedrive = next(
        (
            Path(value)
            for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
            if (value := os.environ.get(key)) and Path(value).is_dir()
        ),
        None,
    )
    if onedrive is None and sys.platform == "win32":
        candidate = Path.home() / "OneDrive"
        if candidate.is_dir():
            onedrive = candidate
    if onedrive is not None:
        return str(onedrive / "RamaoCortes" / "backups")
    return str(Path(DB_PATH).resolve().parent / "backups")


def set_backup_dir(directory):
    """Persist a user-selected backup folder without moving the live database."""
    path = Path(directory).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    conn = get_connection(auto_backup=False)
    try:
        conn.execute(
            "UPDATE configuracoes SET backup_dir = ? WHERE id = 1", (str(path),)
        )
        conn.commit()
    finally:
        conn.close()
    return str(path)

# ==========================================================
# CONEXÃO COM O BANCO
# ==========================================================
class _AppConnection(sqlite3.Connection):
    auto_backup = False

    def commit(self):
        global LAST_BACKUP_ERROR
        super().commit()
        if not self.auto_backup:
            return
        try:
            from utils.backup_utils import make_backup

            make_backup()
            LAST_BACKUP_ERROR = None
        except Exception as error:
            LAST_BACKUP_ERROR = str(error)
            logger.exception("Dados salvos localmente, mas o backup falhou.")


def get_backup_error():
    """Return and clear the latest post-commit backup error, if any."""
    global LAST_BACKUP_ERROR
    error, LAST_BACKUP_ERROR = LAST_BACKUP_ERROR, None
    return error


def get_connection(auto_backup=True, allow_plaintext=False):
    """Open a connection with foreign keys enabled and optional post-commit backup."""
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = open_database(
        DB_PATH, auto_backup=auto_backup, allow_plaintext=allow_plaintext
    )
    if os.name != "nt" and os.path.exists(DB_PATH):
        os.chmod(DB_PATH, 0o600)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    except Exception:
        conn.close()
        raise

# ==========================================================
# INICIALIZAR BANCO DE DADOS
# ==========================================================
def init_database(allow_plaintext=False):
    conn = get_connection(
        auto_backup=False, allow_plaintext=allow_plaintext
    )
    try:
        from database.migrations import migrate

        version = conn.execute("PRAGMA user_version").fetchone()[0]
        existing_tables = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        if version == 0 and existing_tables and not allow_plaintext:
            from utils.backup_utils import make_backup
            make_backup()

        migrate(conn)
        cursor = conn.cursor()

        if not cursor.execute(
            "SELECT 1 FROM configuracoes WHERE id = 1"
        ).fetchone():
            cursor.execute('''
                INSERT INTO configuracoes
                    (id, meta_mensal, percentual_sinuca, backup_auto, notificacoes)
                VALUES (1, 7000.00, 0.0, 1, 1)
            ''')

        if cursor.execute("SELECT COUNT(*) FROM barbeiros").fetchone()[0] == 0:
            cursor.execute("INSERT INTO barbeiros (nome) VALUES (?)", ("Barbeiro 1",))
            servicos = (
                ("Corte", 40.0), ("Barba", 25.0), ("Corte e Barba", 60.0),
                ("Sobrancelha", 5.0), ("Acabamento", 15.0),
                ("Platinado", 100.0), ("Corte e Progressiva", 120.0),
                ("Corte e Luzes", 110.0), ("Relaxamento", 25.0),
                ("Penteado", 25.0), ("Luzes", 0.0),
                ("Progressiva", 0.0), ("Outros", 0.0),
            )
            cursor.executemany(
                "INSERT INTO servicos (nome, preco_sugerido) VALUES (?, ?)",
                servicos,
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    logger.info("Banco de dados em: %s", DB_PATH)
# CONFIGURAÇÕES GERAIS
# ==========================================================
def get_config(chave, default=None):
    """Return a setting by its validated database column name."""
    conn = get_connection(auto_backup=False)
    try:
        columns = {
            row[1] for row in conn.execute('PRAGMA table_info("configuracoes")')
        }
        if chave not in columns:
            return default
        row = conn.execute(
            f'SELECT "{chave}" FROM configuracoes WHERE id = 1'
        ).fetchone()
        return row[0] if row and row[0] is not None else default
    finally:
        conn.close()


def set_config(chave, valor):
    """Update an existing setting using a validated column name."""
    conn = get_connection()
    try:
        columns = {
            row[1] for row in conn.execute('PRAGMA table_info("configuracoes")')
        }
        if chave not in columns:
            raise ValueError(f"Configuração desconhecida: {chave}")
        conn.execute(
            f'UPDATE configuracoes SET "{chave}" = ? WHERE id = 1', (valor,)
        )
        conn.commit()
    finally:
        conn.close()


# ==========================================================
# CHAVE PIX DO BARBEIRO
# ==========================================================
def get_chave_pix_barbeiro(barbeiro_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT chave_pix FROM barbeiros WHERE id = ?', (barbeiro_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row and row[0] else None


# ==========================================================
# FICHAS DE SINUCA
# ==========================================================
def registrar_venda_fichas(data, quantidade, valor_unitario, forma_pagamento):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO fichas_sinuca (data, quantidade, valor_unitario, forma_pagamento)
            VALUES (?, ?, ?, ?)
        ''', (data, quantidade, valor_unitario, forma_pagamento))
        conn.commit()
        return True, cursor.lastrowid
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()


def anular_venda_fichas(ficha_id, reason):
    normalized_reason = (reason or "").strip()
    if not normalized_reason:
        raise ValueError("Informe o motivo da anulação.")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            "UPDATE fichas_sinuca SET ativo = 0, cancelamento_motivo = ? "
            "WHERE id = ? AND ativo = 1",
            (normalized_reason, ficha_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Venda não encontrada ou já anulada.")
        conn.execute(
            "INSERT INTO audit_log "
            "(evento, entidade, entidade_id, detalhe, criado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                "anulacao",
                "venda_sinuca",
                ficha_id,
                normalized_reason,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def listar_fichas(data_inicio, data_fim):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, data, quantidade, valor_unitario, forma_pagamento
        FROM fichas_sinuca
        WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)
        ORDER BY data DESC, id DESC
    ''', (data_inicio, data_fim))
    res = cursor.fetchall()
    conn.close()
    return res


def calcular_faturamento_sinuca(data_inicio, data_fim):
    """Retorna bruto, percentual de repasse configurado, valor repassado e líquido da barbearia."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COALESCE(SUM(quantidade * valor_unitario), 0)
        FROM fichas_sinuca
        WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)
    ''', (data_inicio, data_fim))
    bruto = cursor.fetchone()[0] or 0.0
    conn.close()

    try:
        percentual = float(get_config('percentual_sinuca', 0) or 0)
    except ValueError:
        percentual = 0.0

    repasse = bruto * (percentual / 100)
    liquido = bruto - repasse
    return {'bruto': bruto, 'percentual': percentual, 'repasse': repasse, 'liquido': liquido}


# ==========================================================
# REGISTRAR ATENDIMENTO
# ==========================================================
def register_attendance(
    data_atendimento,
    atendente_id,
    cobrador_id,
    servicos_ids,
    valor_cobrado,
    formas_pagamento,
    cliente_id=None,
    observacao="",
    contrato_plano_id=None,
    appointment_id=None,
):
    conn = None
    try:
        from utils.user_session import get_current_user, require_screen_access

        require_screen_access("atendimento")
        current_user = get_current_user()
        if current_user.role == "barbeiro" and (
            current_user.barber_id != atendente_id
            or current_user.barber_id != cobrador_id
        ):
            raise PermissionError("O barbeiro só pode registrar os próprios atendimentos.")
        normalized_services = [int(item) for item in servicos_ids]
        if not normalized_services:
            raise ValueError("Selecione pelo menos um serviço.")
        unique_services = list(dict.fromkeys(normalized_services))
        total_amount = Decimal(str(valor_cobrado)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if not total_amount.is_finite() or total_amount < 0:
            raise ValueError("O total do atendimento não pode ser negativo.")
        normalized_payments = []
        payment_total = Decimal("0.00")
        for payment_method, amount in formas_pagamento:
            payment_amount = Decimal(str(amount)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if not payment_amount.is_finite() or payment_amount < 0:
                raise ValueError("Os valores de pagamento não podem ser negativos.")
            if payment_amount:
                normalized_payments.append((payment_method, payment_amount))
                payment_total += payment_amount
        if payment_total != total_amount:
            raise ValueError(
                "A soma das formas de pagamento deve ser igual ao total cobrado."
            )

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('BEGIN IMMEDIATE')

        booked_services = None
        if appointment_id is not None:
            appointment = cursor.execute(
                "SELECT cliente_id, barbeiro_id, status FROM agendamentos WHERE id = ?",
                (appointment_id,),
            ).fetchone()
            linked = cursor.execute(
                "SELECT 1 FROM atendimentos WHERE agendamento_id = ?",
                (appointment_id,),
            ).fetchone()
            if (
                not appointment
                or appointment[2] not in ("Agendado", "Confirmado")
                or linked
            ):
                raise ValueError("Este agendamento já foi encerrado ou não está disponível.")
            if appointment[1] != atendente_id or (
                cliente_id is not None and appointment[0] != cliente_id
            ):
                raise ValueError("Cliente ou barbeiro não corresponde ao agendamento.")
            if cliente_id is None:
                cliente_id = appointment[0]
            booked_services = cursor.execute(
                "SELECT servico_id, preco FROM agendamento_servicos "
                "WHERE agendamento_id = ? ORDER BY id",
                (appointment_id,),
            ).fetchall()
            if (
                not booked_services
                or any(row[0] is None for row in booked_services)
                or [row[0] for row in booked_services] != normalized_services
            ):
                raise ValueError("Os serviços não correspondem ao agendamento.")

        usos_restantes_plano = None
        if contrato_plano_id is not None:
            if cliente_id is None:
                raise ValueError("É necessário informar o cliente do contrato.")
            cursor.execute('''
                SELECT usos_restantes
                FROM clientes_planos
                WHERE id = ? AND cliente_id = ? AND status = 'Ativo'
                  AND usos_restantes > 0
            ''', (contrato_plano_id, cliente_id))
            plano = cursor.fetchone()
            if not plano:
                raise ValueError("O contrato selecionado não está ativo ou não possui usos.")
            usos_restantes_plano = plano[0] - 1
        
        placeholders = ",".join("?" for _ in unique_services)
        services = cursor.execute(
            f"SELECT id, preco_sugerido FROM servicos "
            f"WHERE ativo = 1 AND id IN ({placeholders})",
            unique_services,
        ).fetchall()
        if len(services) != len(unique_services):
            raise ValueError("Um ou mais serviços não estão ativos.")
        prices = {row[0]: float(row[1]) for row in services}
        total_sugerido = sum(
            row[1] for row in booked_services
        ) if booked_services is not None else sum(
            prices[service_id] for service_id in normalized_services
        )
        
        cursor.execute('''
            INSERT INTO atendimentos (
                data, barbeiro_atendeu_id, barbeiro_cobrou_id, cliente_id,
                valor_sugerido_total, valor_cobrado_total, observacao,
                contrato_plano_id, agendamento_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data_atendimento, atendente_id, cobrador_id, cliente_id,
            total_sugerido, float(total_amount), observacao, contrato_plano_id,
            appointment_id,
        ))
        atendimento_id = cursor.lastrowid
        
        for index, serv_id in enumerate(normalized_services):
            if booked_services is None:
                cursor.execute(
                    """INSERT INTO atendimento_servicos
                       (atendimento_id, servico_id, preco_na_hora)
                       VALUES (?, ?, (SELECT preco_sugerido FROM servicos WHERE id = ?))""",
                    (atendimento_id, serv_id, serv_id),
                )
            else:
                cursor.execute(
                    """INSERT INTO atendimento_servicos
                       (atendimento_id, servico_id, preco_na_hora)
                       VALUES (?, ?, ?)""",
                    (atendimento_id, serv_id, booked_services[index][1]),
                )
            
        cursor.executemany(
            '''
            INSERT INTO pagamentos (atendimento_id, forma, valor)
            VALUES (?, ?, ?)
            ''',
            [
                (atendimento_id, form, float(value))
                for form, value in normalized_payments
            ],
        )

        if contrato_plano_id is not None:
            # Atomic decrement using SQL to prevent double consumption
            cursor.execute('''
                UPDATE clientes_planos
                SET usos_restantes = usos_restantes - 1,
                    status = CASE WHEN usos_restantes - 1 = 0 THEN 'Expirado' ELSE status END
                WHERE id = ? AND cliente_id = ? AND status = 'Ativo'
                  AND usos_restantes > 0
            ''', (contrato_plano_id, cliente_id))
            if cursor.rowcount != 1:
                raise ValueError("O contrato selecionado não está ativo ou não possui usos.")

        if appointment_id is not None:
            cursor.execute(
                "UPDATE agendamentos SET status = 'Concluído' "
                "WHERE id = ? AND status IN ('Agendado', 'Confirmado')",
                (appointment_id,),
            )
            if cursor.rowcount != 1:
                raise ValueError("O agendamento já foi alterado por outro processo.")
                
        conn.commit()
        return True, {
            "attendance_id": atendimento_id,
            "plan_usages_remaining": usos_restantes_plano,
        }
    except Exception as e:
        if conn:
            conn.rollback()
        return False, str(e)
    finally:
        if conn:
            conn.close()


def update_attendance_amount(attendance_id, amount):
    """Update an attendance total and reconcile all payment rows atomically."""
    try:
        new_total = Decimal(str(amount)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Informe um valor válido.") from error
    if not new_total.is_finite() or new_total < 0:
        raise ValueError("O valor não pode ser negativo.")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute(
            "SELECT valor_cobrado_total FROM atendimentos "
            "WHERE id = ? AND ativo = 1",
            (attendance_id,),
        ).fetchone()
        if not current:
            raise ValueError("Atendimento não encontrado ou já anulado.")
        payments = conn.execute(
            "SELECT id, valor FROM pagamentos WHERE atendimento_id = ? ORDER BY id",
            (attendance_id,),
        ).fetchall()
        if not payments and new_total:
            raise ValueError(
                "Este atendimento não tem forma de pagamento registrada; "
                "não é possível alterar o valor com segurança."
            )

        old_total = sum(
            (Decimal(str(row[1])) for row in payments), Decimal("0.00")
        )
        if payments:
            if old_total > 0:
                updated_values = []
                allocated = Decimal("0.00")
                for payment_id, value in payments[:-1]:
                    share = (
                        new_total * Decimal(str(value)) / old_total
                    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    updated_values.append((payment_id, share))
                    allocated += share
                updated_values.append(
                    (payments[-1][0], new_total - allocated)
                )
            else:
                updated_values = [(payments[0][0], new_total)]
                updated_values.extend(
                    (payment_id, Decimal("0.00"))
                    for payment_id, _ in payments[1:]
                )
            conn.executemany(
                "UPDATE pagamentos SET valor = ? WHERE id = ?",
                [(float(value), payment_id) for payment_id, value in updated_values],
            )

        conn.execute(
            "UPDATE atendimentos SET valor_cobrado_total = ? "
            "WHERE id = ? AND ativo = 1",
            (float(new_total), attendance_id),
        )
        conn.execute(
            "INSERT INTO audit_log "
            "(evento, entidade, entidade_id, detalhe, criado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                "ajuste_valor",
                "atendimento",
                attendance_id,
                f"Total ajustado para R$ {new_total:.2f}; formas preservadas.",
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cancel_attendance(attendance_id, reason):
    """Cancel an attendance without deleting its financial or service history."""
    normalized_reason = (reason or "").strip()
    if not normalized_reason:
        raise ValueError("Informe o motivo da anulação.")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        attendance = conn.execute(
            "SELECT contrato_plano_id FROM atendimentos "
            "WHERE id = ? AND ativo = 1",
            (attendance_id,),
        ).fetchone()
        if not attendance:
            raise ValueError("Atendimento não encontrado ou já anulado.")
        contract_id = attendance[0]
        cursor = conn.execute(
            "UPDATE atendimentos SET ativo = 0, cancelamento_motivo = ? "
            "WHERE id = ? AND ativo = 1",
            (normalized_reason, attendance_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Atendimento não encontrado ou já anulado.")
        if contract_id is not None:
            conn.execute(
                """
                UPDATE clientes_planos
                SET usos_restantes = usos_restantes + 1,
                    status = CASE
                        WHEN date(data_vencimento) >= date('now') THEN 'Ativo'
                        ELSE 'Expirado'
                    END
                WHERE id = ? AND status IN ('Ativo', 'Expirado')
                """,
                (contract_id,),
            )
        conn.execute(
            "INSERT INTO audit_log "
            "(evento, entidade, entidade_id, detalhe, criado_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                "anulacao",
                "atendimento",
                attendance_id,
                normalized_reason,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_appointments(day, barber_id=None):
    """Return all appointments for an ISO date, ordered by start time."""
    from utils.user_session import get_current_user, require_screen_access

    require_screen_access("agenda")
    current_user = get_current_user()
    if current_user.role == "barbeiro":
        barber_id = current_user.barber_id
    conn = get_connection(auto_backup=False)
    try:
        query = """
            SELECT a.id, a.inicio, a.duracao_min, a.status, a.observacao,
                   c.id, c.nome, c.telefone, b.id, b.nome,
                   COALESCE(GROUP_CONCAT(s.nome, ', '), '')
            FROM agendamentos a
            JOIN clientes c ON c.id = a.cliente_id
            JOIN barbeiros b ON b.id = a.barbeiro_id
            LEFT JOIN agendamento_servicos s ON s.agendamento_id = a.id
            WHERE date(a.inicio) = date(?)
        """
        params = [day]
        if barber_id is not None:
            query += " AND a.barbeiro_id = ?"
            params.append(barber_id)
        query += " GROUP BY a.id ORDER BY a.inicio, a.id"
        return conn.execute(
            query,
            params,
        ).fetchall()
    finally:
        conn.close()


def get_appointment_checkout(appointment_id):
    """Return the snapshot needed to complete an open booking as an attendance."""
    from utils.user_session import get_current_user, require_screen_access

    require_screen_access("agenda")
    conn = get_connection(auto_backup=False)
    try:
        appointment = conn.execute(
            """SELECT a.id, a.inicio, a.status, a.cliente_id, c.nome,
                      a.barbeiro_id, b.nome, a.observacao
               FROM agendamentos a
               JOIN clientes c ON c.id = a.cliente_id
               JOIN barbeiros b ON b.id = a.barbeiro_id
               WHERE a.id = ?""",
            (appointment_id,),
        ).fetchone()
        if not appointment or appointment[2] not in ("Agendado", "Confirmado"):
            raise ValueError("Este agendamento já foi encerrado ou não está disponível.")
        current_user = get_current_user()
        if (
            current_user.role == "barbeiro"
            and appointment[5] != current_user.barber_id
        ):
            raise PermissionError("O barbeiro só pode acessar a própria agenda.")
        services = conn.execute(
            """SELECT servico_id, nome, preco, duracao_min
               FROM agendamento_servicos
               WHERE agendamento_id = ? ORDER BY id""",
            (appointment_id,),
        ).fetchall()
        if not services:
            raise ValueError("O agendamento não possui serviços registrados.")
        return {
            "id": appointment[0],
            "inicio": appointment[1],
            "status": appointment[2],
            "cliente_id": appointment[3],
            "cliente": appointment[4],
            "barbeiro_id": appointment[5],
            "barbeiro": appointment[6],
            "observacao": appointment[7],
            "servicos": services,
        }
    finally:
        conn.close()


def complete_appointment(appointment_id, amount, payment_methods):
    """Create the payment and attendance while closing the appointment atomically."""
    appointment = get_appointment_checkout(appointment_id)
    service_ids = [service[0] for service in appointment["servicos"]]
    if any(service_id is None for service_id in service_ids):
        raise ValueError("Um serviço do agendamento foi removido; revise o cadastro.")
    success, result = register_attendance(
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        appointment["barbeiro_id"],
        appointment["barbeiro_id"],
        service_ids,
        amount,
        payment_methods,
        appointment["cliente_id"],
        appointment["observacao"],
        appointment_id=appointment_id,
    )
    if not success:
        raise ValueError(result)
    return result


def _validate_appointment_slot(conn, barber_id, start, duration, exclude_id=None):
    settings = conn.execute(
        "SELECT agenda_inicio, agenda_fim, agenda_dias "
        "FROM configuracoes WHERE id = 1"
    ).fetchone()
    if not settings:
        raise RuntimeError("As configurações da agenda não foram inicializadas.")
    opening, closing, business_days = settings
    allowed_days = {int(day) for day in business_days.split(",") if day}
    if start.weekday() not in allowed_days:
        raise ValueError("A barbearia não atende nesse dia da semana.")
    opening_time = datetime.strptime(opening, "%H:%M").time()
    closing_time = datetime.strptime(closing, "%H:%M").time()
    end = start + timedelta(minutes=duration)
    if (
        end.date() != start.date()
        or start.time() < opening_time
        or end.time() > closing_time
    ):
        raise ValueError(f"Os agendamentos devem terminar entre {opening} e {closing}.")

    conflict_query = """
        SELECT 1 FROM agendamentos
        WHERE barbeiro_id = ?
          AND status NOT IN ('Cancelado', 'Não compareceu')
          AND datetime(inicio) < datetime(?, '+' || ? || ' minutes')
          AND datetime(inicio, '+' || duracao_min || ' minutes') > datetime(?)
    """
    params = [barber_id, start.isoformat(sep=" "), duration, start.isoformat(sep=" ")]
    if exclude_id is not None:
        conflict_query += " AND id != ?"
        params.append(exclude_id)
    if conn.execute(conflict_query + " LIMIT 1", params).fetchone():
        raise ValueError("Esse barbeiro já possui um agendamento nesse horário.")


def create_appointment(client_name, phone, barber_id, start_at, service_ids, notes=""):
    """Create a booking after validating business hours and barber availability."""
    from utils.user_session import get_current_user, require_screen_access

    require_screen_access("agenda")
    current_user = get_current_user()
    if current_user.role == "barbeiro" and current_user.barber_id != barber_id:
        raise PermissionError("O barbeiro só pode agendar para a própria agenda.")
    name = (client_name or "").strip()
    phone = (phone or "").strip()
    normalized_services = list(dict.fromkeys(int(item) for item in service_ids))
    try:
        start = datetime.fromisoformat(start_at)
    except (TypeError, ValueError) as error:
        raise ValueError("Informe uma data e hora válidas.") from error
    if start.tzinfo is not None:
        raise ValueError("Use o horário local da barbearia, sem fuso horário.")
    if not name or not normalized_services:
        raise ValueError("Informe o cliente e pelo menos um serviço.")
    if start <= datetime.now():
        raise ValueError("O horário do agendamento precisa ser futuro.")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        barber = conn.execute(
            "SELECT 1 FROM barbeiros WHERE id = ? AND ativo = 1", (barber_id,)
        ).fetchone()
        if not barber:
            raise ValueError("Selecione um barbeiro ativo.")

        placeholders = ",".join("?" for _ in normalized_services)
        services = conn.execute(
            f"""
            SELECT id, nome, preco_sugerido, duracao_min
            FROM servicos
            WHERE ativo = 1 AND id IN ({placeholders})
            """,
            normalized_services,
        ).fetchall()
        services_by_id = {row[0]: row for row in services}
        if len(services_by_id) != len(normalized_services):
            raise ValueError("Um ou mais serviços não estão disponíveis.")
        ordered_services = [services_by_id[item] for item in normalized_services]
        duration = sum(max(1, int(row[3] or 30)) for row in ordered_services)
        _validate_appointment_slot(conn, barber_id, start, duration)

        client = conn.execute(
            "SELECT id, telefone FROM clientes "
            "WHERE ativo = 1 AND nome = ? COLLATE NOCASE "
            "ORDER BY id LIMIT 1",
            (name,),
        ).fetchone()
        if client:
            client_id = client[0]
            if phone and not client[1]:
                conn.execute(
                    "UPDATE clientes SET telefone = ? WHERE id = ?",
                    (phone, client_id),
                )
        else:
            cursor = conn.execute(
                "INSERT INTO clientes (nome, telefone) VALUES (?, ?)",
                (name, phone or None),
            )
            client_id = cursor.lastrowid

        cursor = conn.execute(
            """
            INSERT INTO agendamentos
                (cliente_id, barbeiro_id, inicio, duracao_min, status,
                 observacao, criado_em)
            VALUES (?, ?, ?, ?, 'Agendado', ?, ?)
            """,
            (
                client_id,
                barber_id,
                start.isoformat(sep=" "),
                duration,
                notes.strip(),
                datetime.now().isoformat(sep=" ", timespec="seconds"),
            ),
        )
        appointment_id = cursor.lastrowid
        conn.executemany(
            """
            INSERT INTO agendamento_servicos
                (agendamento_id, servico_id, nome, preco, duracao_min)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (appointment_id, row[0], row[1], row[2], row[3] or 30)
                for row in ordered_services
            ],
        )
        conn.commit()
        return appointment_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reschedule_appointment(appointment_id, start_at):
    from utils.user_session import get_current_user, require_screen_access

    require_screen_access("agenda")
    try:
        start = datetime.fromisoformat(start_at)
    except (TypeError, ValueError) as error:
        raise ValueError("Informe uma data e hora válidas.") from error
    if start.tzinfo is not None or start <= datetime.now():
        raise ValueError("Informe um horário futuro no horário local da barbearia.")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        appointment = conn.execute(
            "SELECT barbeiro_id, duracao_min, status FROM agendamentos WHERE id = ?",
            (appointment_id,),
        ).fetchone()
        current_user = get_current_user()
        if current_user.role == "barbeiro" and (
            not appointment or appointment[0] != current_user.barber_id
        ):
            raise PermissionError("O barbeiro só pode remarcar a própria agenda.")
        if not appointment or appointment[2] in (
            "Concluído",
            "Cancelado",
            "Não compareceu",
        ):
            raise ValueError("Esse agendamento não pode ser remarcado.")
        _validate_appointment_slot(conn, appointment[0], start, appointment[1], appointment_id)
        conn.execute(
            "UPDATE agendamentos SET inicio = ?, status = 'Agendado' WHERE id = ?",
            (start.isoformat(sep=" "), appointment_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_appointment_status(appointment_id, status):
    from utils.user_session import get_current_user, require_screen_access

    require_screen_access("agenda")
    transitions = {
        "Agendado": {"Confirmado", "Cancelado", "Não compareceu"},
        "Confirmado": {"Cancelado", "Não compareceu"},
    }
    if status not in {
        "Agendado",
        "Confirmado",
        "Concluído",
        "Cancelado",
        "Não compareceu",
    }:
        raise ValueError("Status de agendamento inválido.")
    conn = get_connection()
    try:
        current = conn.execute(
            "SELECT status, barbeiro_id FROM agendamentos WHERE id = ?",
            (appointment_id,),
        ).fetchone()
        user = get_current_user()
        if user.role == "barbeiro" and (
            not current or current[1] != user.barber_id
        ):
            raise PermissionError("O barbeiro só pode atualizar a própria agenda.")
        if not current or status not in transitions.get(current[0], set()):
            raise ValueError("Transição de status não permitida para este agendamento.")
        cursor = conn.execute(
            "UPDATE agendamentos SET status = ? WHERE id = ? AND status = ?",
            (status, appointment_id, current[0]),
        )
        if cursor.rowcount != 1:
            raise ValueError("O agendamento foi alterado por outro processo.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
