"""Non-destructive, versioned SQLite schema migrations."""

from datetime import datetime


LATEST_SCHEMA_VERSION = 5


def _ensure_column(conn, table, column, definition):
    existing = {
        row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    }
    if column not in existing:
        conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {definition}')


def _migration_1(conn):
    """Adopt the existing schema as v1 and safely fill missing structures."""
    statements = (
        '''CREATE TABLE IF NOT EXISTS barbeiros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            ativo INTEGER DEFAULT 1,
            chave_pix TEXT
        )''',
        '''CREATE TABLE IF NOT EXISTS servicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            preco_sugerido REAL NOT NULL,
            ativo INTEGER DEFAULT 1
        )''',
        '''CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            telefone TEXT
        )''',
        '''CREATE TABLE IF NOT EXISTS planos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            preco REAL NOT NULL,
            qtd_uso INTEGER NOT NULL,
            validade_dias INTEGER NOT NULL
        )''',
        '''CREATE TABLE IF NOT EXISTS atendimentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL,
            barbeiro_atendeu_id INTEGER,
            barbeiro_cobrou_id INTEGER,
            cliente_id INTEGER,
            valor_sugerido_total REAL,
            valor_cobrado_total REAL,
            observacao TEXT,
            FOREIGN KEY(barbeiro_atendeu_id) REFERENCES barbeiros(id),
            FOREIGN KEY(barbeiro_cobrou_id) REFERENCES barbeiros(id)
        )''',
        '''CREATE TABLE IF NOT EXISTS atendimento_servicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            atendimento_id INTEGER,
            servico_id INTEGER,
            preco_na_hora REAL,
            FOREIGN KEY(atendimento_id) REFERENCES atendimentos(id),
            FOREIGN KEY(servico_id) REFERENCES servicos(id)
        )''',
        '''CREATE TABLE IF NOT EXISTS pagamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            atendimento_id INTEGER,
            forma TEXT NOT NULL,
            valor REAL NOT NULL,
            FOREIGN KEY(atendimento_id) REFERENCES atendimentos(id)
        )''',
        '''CREATE TABLE IF NOT EXISTS clientes_planos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER,
            plano_id INTEGER,
            data_contratacao TEXT NOT NULL,
            data_vencimento TEXT NOT NULL,
            usos_restantes INTEGER NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id),
            FOREIGN KEY(plano_id) REFERENCES planos(id)
        )''',
        '''CREATE TABLE IF NOT EXISTS configuracoes (
            id INTEGER PRIMARY KEY,
            meta_mensal REAL,
            percentual_sinuca REAL,
            backup_auto INTEGER,
            notificacoes INTEGER
        )''',
        '''CREATE TABLE IF NOT EXISTS fichas_sinuca (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL,
            quantidade INTEGER NOT NULL,
            valor_unitario REAL NOT NULL,
            forma_pagamento TEXT NOT NULL
        )''',
        '''CREATE TABLE IF NOT EXISTS anotacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL,
            texto TEXT NOT NULL
        )''',
        '''CREATE TABLE IF NOT EXISTS pendentes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_nome TEXT NOT NULL,
            descricao TEXT NOT NULL,
            valor REAL DEFAULT 0,
            data_pendente TEXT NOT NULL,
            data_prevista TEXT,
            status TEXT DEFAULT 'Pendente',
            barbeiro_id INTEGER,
            FOREIGN KEY(barbeiro_id) REFERENCES barbeiros(id)
        )''',
    )
    for statement in statements:
        conn.execute(statement)

    # These columns were added by older in-app migrations. Keep that behavior
    # while recording it in the schema version instead of guessing on each boot.
    _ensure_column(conn, "clientes", "telefone", "TEXT")
    _ensure_column(conn, "barbeiros", "chave_pix", "TEXT")

    # Older configuration tables may not have used an id column. Preserve all
    # existing columns and rows; add missing fields rather than dropping data.
    config_columns = {
        row[1] for row in conn.execute('PRAGMA table_info("configuracoes")')
    }
    if "id" not in config_columns:
        _ensure_column(conn, "configuracoes", "id", "INTEGER")
        conn.execute('UPDATE configuracoes SET id = rowid WHERE id IS NULL')
    for column, definition in (
        ("meta_mensal", "REAL"),
        ("percentual_sinuca", "REAL"),
        ("backup_auto", "INTEGER"),
        ("notificacoes", "INTEGER"),
    ):
        _ensure_column(conn, "configuracoes", column, definition)


def _migration_2(conn):
    """Add appointment scheduling and the settings it depends on."""
    _ensure_column(conn, "servicos", "duracao_min", "INTEGER NOT NULL DEFAULT 30")
    for column, definition in (
        ("backup_dir", "TEXT"),
        ("agenda_inicio", "TEXT NOT NULL DEFAULT '09:00'"),
        ("agenda_fim", "TEXT NOT NULL DEFAULT '21:00'"),
        ("agenda_dias", "TEXT NOT NULL DEFAULT '1,2,3,4,5,6'"),
    ):
        _ensure_column(conn, "configuracoes", column, definition)

    conn.execute(
        """CREATE TABLE IF NOT EXISTS agendamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL,
            barbeiro_id INTEGER NOT NULL,
            inicio TEXT NOT NULL,
            duracao_min INTEGER NOT NULL CHECK (duracao_min > 0),
            status TEXT NOT NULL DEFAULT 'Agendado'
                CHECK (status IN ('Agendado', 'Confirmado', 'Concluído',
                                  'Cancelado', 'Não compareceu')),
            observacao TEXT NOT NULL DEFAULT '',
            criado_em TEXT NOT NULL,
            FOREIGN KEY (cliente_id) REFERENCES clientes(id) ON DELETE RESTRICT,
            FOREIGN KEY (barbeiro_id) REFERENCES barbeiros(id) ON DELETE RESTRICT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS agendamento_servicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agendamento_id INTEGER NOT NULL,
            servico_id INTEGER,
            nome TEXT NOT NULL,
            preco REAL NOT NULL,
            duracao_min INTEGER NOT NULL CHECK (duracao_min > 0),
            FOREIGN KEY (agendamento_id) REFERENCES agendamentos(id) ON DELETE CASCADE,
            FOREIGN KEY (servico_id) REFERENCES servicos(id) ON DELETE SET NULL
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_agendamentos_inicio "
        "ON agendamentos(inicio, barbeiro_id, status)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_agendamentos_cliente "
        "ON agendamentos(cliente_id, inicio)"
    )


def _migration_3(conn):
    """Add administrator PIN storage and client archival support."""
    for column, definition in (
        ("admin_pin_salt", "TEXT"),
        ("admin_pin_hash", "TEXT"),
        ("admin_pin_iterations", "INTEGER NOT NULL DEFAULT 310000"),
    ):
        _ensure_column(conn, "configuracoes", column, definition)
    _ensure_column(conn, "clientes", "ativo", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(conn, "atendimentos", "ativo", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(conn, "atendimentos", "cancelamento_motivo", "TEXT")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            evento TEXT NOT NULL,
            entidade TEXT NOT NULL,
            entidade_id INTEGER,
            detalhe TEXT NOT NULL DEFAULT '',
            criado_em TEXT NOT NULL
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_clientes_nome_ativo "
        "ON clientes(ativo, nome)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_atendimentos_active_date "
        "ON atendimentos(ativo, date(data))"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_pagamentos_atendimento "
        "ON pagamentos(atendimento_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_clientes_planos_cliente_status "
        "ON clientes_planos(cliente_id, status)"
    )

def _migration_4(conn):
    """Preserve canceled billiards sales and add query indexes."""
    _ensure_column(conn, "fichas_sinuca", "ativo", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(conn, "fichas_sinuca", "cancelamento_motivo", "TEXT")
    _ensure_column(
        conn,
        "atendimentos",
        "contrato_plano_id",
        "INTEGER REFERENCES clientes_planos(id) ON DELETE SET NULL",
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_fichas_sinuca_active_date "
        "ON fichas_sinuca(ativo, date(data))"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_atendimentos_active_client "
        "ON atendimentos(ativo, cliente_id)"
    )


def _migration_5(conn):
    """Link completed appointments to one attendance and add employee accounts."""
    _ensure_column(
        conn,
        "atendimentos",
        "agendamento_id",
        "INTEGER REFERENCES agendamentos(id) ON DELETE RESTRICT",
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_atendimentos_agendamento "
        "ON atendimentos(agendamento_id) WHERE agendamento_id IS NOT NULL"
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS funcionarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL COLLATE NOCASE UNIQUE,
            perfil TEXT NOT NULL CHECK (perfil IN ('recepcao', 'barbeiro')),
            barbeiro_id INTEGER,
            pin_salt TEXT NOT NULL,
            pin_hash TEXT NOT NULL,
            pin_iterations INTEGER NOT NULL DEFAULT 310000,
            ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
            tentativas_falhas INTEGER NOT NULL DEFAULT 0,
            bloqueado_ate TEXT,
            criado_em TEXT NOT NULL,
            CHECK (
                (perfil = 'barbeiro' AND barbeiro_id IS NOT NULL)
                OR (perfil = 'recepcao' AND barbeiro_id IS NULL)
            ),
            FOREIGN KEY (barbeiro_id) REFERENCES barbeiros(id) ON DELETE RESTRICT
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_funcionarios_ativos "
        "ON funcionarios(ativo, nome)"
    )


_MIGRATIONS = {
    1: _migration_1,
    2: _migration_2,
    3: _migration_3,
    4: _migration_4,
    5: _migration_5,
}


def migrate(conn):
    conn.execute('''
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
    ''')
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    applied_versions = {
        row[0]
        for row in conn.execute(
            "SELECT version FROM schema_migrations"
        ).fetchall()
    }
    recorded_version = max(applied_versions, default=0)

    if current > LATEST_SCHEMA_VERSION:
        raise RuntimeError(
            f"O banco está na versão {current}, superior à suportada "
            f"({LATEST_SCHEMA_VERSION})."
        )
    if recorded_version > LATEST_SCHEMA_VERSION:
        raise RuntimeError(
            f"O banco registra a migration {recorded_version}, superior à "
            f"suportada ({LATEST_SCHEMA_VERSION})."
        )

    if recorded_version > current:
        missing_versions = set(range(current + 1, recorded_version + 1)) - applied_versions
        if missing_versions:
            missing = ", ".join(map(str, sorted(missing_versions)))
            raise RuntimeError(
                f"O histórico de migrations está incompleto; faltam as versões {missing}."
            )
        current = recorded_version
        conn.execute(f"PRAGMA user_version = {current}")
        conn.commit()

    for version in range(current + 1, LATEST_SCHEMA_VERSION + 1):
        migration = _MIGRATIONS.get(version)
        if migration is None:
            raise RuntimeError(f"Migration {version} não encontrada.")
        conn.execute("BEGIN IMMEDIATE")
        try:
            migration(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, datetime.now().isoformat(timespec="seconds")),
            )
            conn.execute(f"PRAGMA user_version = {version}")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
