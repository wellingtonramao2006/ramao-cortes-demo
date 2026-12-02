import os
from database.sqlite_compat import sqlite3
from datetime import datetime

from database import db_manager

def make_backup():
    demo_database = db_manager.is_demo_database()
    if not db_manager.DB_PASSWORD and not demo_database:
        raise RuntimeError("Desbloqueie o banco antes de criar um backup criptografado.")
    db_path = db_manager.DB_PATH
    backup_dir = db_manager.get_backup_dir()
    if not os.path.isfile(db_path):
        raise FileNotFoundError(f"Banco de dados não encontrado: {db_path}")
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    backup_path = os.path.join(backup_dir, f"RamaoCortes_Backup_{timestamp}.db")
    temporary_path = backup_path + ".partial"
    source = None
    destination = None
    try:
        source = db_manager.open_database(db_path, allow_plaintext=demo_database)
        if demo_database and not db_manager.DB_PASSWORD:
            destination = sqlite3.connect(temporary_path)
            source.backup(destination)
            destination.close()
            destination = None
            result = sqlite3.connect(temporary_path)
            try:
                integrity = result.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                result.close()
            if integrity != "ok":
                raise sqlite3.DatabaseError(f"Backup inválido: {integrity}")
        else:
            source.execute(
                "ATTACH DATABASE ? AS backup KEY ?",
                (temporary_path, db_manager.DB_PASSWORD),
            )
            source.execute("SELECT sqlcipher_export('backup')").fetchone()
            source.execute("DETACH DATABASE backup")
        source.close()
        source = None
        if db_manager.DB_PASSWORD:
            db_manager.validate_encrypted_database(
                temporary_path, db_manager.DB_PASSWORD
            )
        os.replace(temporary_path, backup_path)
        if os.name != "nt":
            os.chmod(backup_path, 0o600)
    except Exception:
        if destination is not None:
            destination.close()
        if source is not None:
            source.close()
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise
    backups = sorted(
        (
            os.path.join(backup_dir, name)
            for name in os.listdir(backup_dir)
            if name.startswith("RamaoCortes_Backup_") and name.endswith(".db")
        ),
        key=os.path.getmtime,
        reverse=True,
    )
    for expired_backup in backups[30:]:
        os.remove(expired_backup)
    return backup_path
