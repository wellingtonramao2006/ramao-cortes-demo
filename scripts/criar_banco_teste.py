"""Create a separate database populated with fictional barbershop records."""

from datetime import date, datetime, time, timedelta
from pathlib import Path

from database import db_manager


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TEST_DB = ROOT_DIR / "database" / "ramao_teste.db"
TEST_BARBERS = tuple(f"Barbeiro Teste {number:02d}" for number in range(1, 4))
TEST_CLIENTS = tuple(f"Cliente Teste {number:02d}" for number in range(1, 11))
DEMO_MARKER = "[DEMO:"


def _insert_demo_workflows(conn):
    clients = {
        name: conn.execute(
            "SELECT id FROM clientes WHERE nome = ?", (name,)
        ).fetchone()[0]
        for name in TEST_CLIENTS
    }
    barbers = {
        name: conn.execute(
            "SELECT id FROM barbeiros WHERE nome = ?", (name,)
        ).fetchone()[0]
        for name in TEST_BARBERS
    }
    services = {
        row[1]: row
        for row in conn.execute(
            "SELECT id, nome, preco_sugerido, duracao_min FROM servicos "
            "WHERE ativo = 1"
        ).fetchall()
    }

    demo_plans = (
        ("Plano Teste Essencial", 120.0, 4, 30),
        ("Plano Teste Premium", 200.0, 8, 30),
    )
    plan_ids = {}
    for name, price, uses, validity in demo_plans:
        conn.execute(
            "INSERT INTO planos (nome, preco, qtd_uso, validade_dias) "
            "SELECT ?, ?, ?, ? WHERE NOT EXISTS "
            "(SELECT 1 FROM planos WHERE nome = ?)",
            (name, price, uses, validity, name),
        )
        plan_ids[name] = conn.execute(
            "SELECT id FROM planos WHERE nome = ? ORDER BY id LIMIT 1",
            (name,),
        ).fetchone()[0]

    contracted_on = date.today().isoformat()
    expires_on = (date.today() + timedelta(days=30)).isoformat()
    for client_name, plan_name, remaining in (
        (TEST_CLIENTS[0], demo_plans[0][0], 3),
        (TEST_CLIENTS[1], demo_plans[1][0], 7),
    ):
        conn.execute(
            """
            INSERT INTO clientes_planos (
                cliente_id, plano_id, data_contratacao, data_vencimento,
                usos_restantes, status
            )
            SELECT ?, ?, ?, ?, ?, 'Ativo'
            WHERE NOT EXISTS (
                SELECT 1 FROM clientes_planos
                WHERE cliente_id = ? AND plano_id = ? AND status = 'Ativo'
            )
            """,
            (
                clients[client_name], plan_ids[plan_name], contracted_on,
                expires_on, remaining, clients[client_name], plan_ids[plan_name],
            ),
        )

    attendance_fixtures = (
        (0, 0, "Corte", 40.0, "PIX"),
        (1, 1, "Corte e Barba", 60.0, "Cartão"),
        (2, 2, "Barba", 25.0, "Dinheiro"),
        (3, 0, "Corte", 40.0, "PIX"),
        (4, 1, "Sobrancelha", 5.0, "Dinheiro"),
        (5, 2, "Corte e Barba", 60.0, "PIX"),
    )
    for index, (client_index, barber_index, service_name, amount, method) in enumerate(
        attendance_fixtures, start=1
    ):
        marker = f"{DEMO_MARKER}attendance:{index:02d}]"
        if conn.execute(
            "SELECT 1 FROM atendimentos WHERE observacao = ?", (marker,)
        ).fetchone():
            continue
        service = services.get(service_name)
        if not service:
            raise RuntimeError(f"Serviço de demonstração indisponível: {service_name}")
        cursor = conn.execute(
            """
            INSERT INTO atendimentos (
                data, barbeiro_atendeu_id, barbeiro_cobrou_id, cliente_id,
                valor_sugerido_total, valor_cobrado_total, observacao, ativo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                (date.today() - timedelta(days=index)).isoformat(),
                barbers[TEST_BARBERS[barber_index]],
                barbers[TEST_BARBERS[barber_index]],
                clients[TEST_CLIENTS[client_index]],
                amount,
                amount,
                marker,
            ),
        )
        attendance_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO atendimento_servicos (
                atendimento_id, servico_id, preco_na_hora
            ) VALUES (?, ?, ?)
            """,
            (attendance_id, service[0], service[2]),
        )
        conn.execute(
            "INSERT INTO pagamentos (atendimento_id, forma, valor) VALUES (?, ?, ?)",
            (attendance_id, method, amount),
        )

    next_open_day = next(
        date.today() + timedelta(days=offset)
        for offset in range(1, 8)
        if (date.today() + timedelta(days=offset)).weekday() in range(1, 7)
    )
    appointment_fixtures = (
        (1, 0, "Corte", "10:00"),
        (3, 1, "Corte e Barba", "11:00"),
        (7, 2, "Barba", "14:00"),
    )
    for index, (client_index, barber_index, service_name, start_time) in enumerate(
        appointment_fixtures, start=1
    ):
        marker = f"{DEMO_MARKER}appointment:{index:02d}]"
        if conn.execute(
            "SELECT 1 FROM agendamentos WHERE observacao = ?", (marker,)
        ).fetchone():
            continue
        service = services.get(service_name)
        if not service:
            raise RuntimeError(f"Serviço de demonstração indisponível: {service_name}")
        start = datetime.combine(
            next_open_day, time.fromisoformat(start_time)
        )
        duration = max(1, int(service[3] or 30))
        cursor = conn.execute(
            """
            INSERT INTO agendamentos (
                cliente_id, barbeiro_id, inicio, duracao_min, status,
                observacao, criado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clients[TEST_CLIENTS[client_index]],
                barbers[TEST_BARBERS[barber_index]],
                start.isoformat(sep=" "),
                duration,
                "Confirmado" if index == 2 else "Agendado",
                marker,
                datetime.now().isoformat(sep=" ", timespec="seconds"),
            ),
        )
        conn.execute(
            """
            INSERT INTO agendamento_servicos (
                agendamento_id, servico_id, nome, preco, duracao_min
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (cursor.lastrowid, service[0], service[1], service[2], duration),
        )

    pending_fixtures = (
        (6, 0, "Saldo de atendimento", 25.0, 5, "Pendente"),
        (7, 1, "Pagamento combinado", 40.0, 2, "Pendente"),
        (8, 2, "Demonstração quitada", 15.0, 4, "Pago"),
    )
    for index, (client_index, barber_index, description, amount, days_old, status) in enumerate(
        pending_fixtures, start=1
    ):
        marker = f"{DEMO_MARKER}pending:{index:02d}] {description}"
        conn.execute(
            """
            INSERT INTO pendentes (
                cliente_nome, descricao, valor, data_pendente, data_prevista,
                status, barbeiro_id
            )
            SELECT ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM pendentes WHERE descricao = ?)
            """,
            (
                TEST_CLIENTS[client_index],
                marker,
                amount,
                (date.today() - timedelta(days=days_old)).isoformat(),
                (date.today() + timedelta(days=3 - days_old)).isoformat(),
                status,
                barbers[TEST_BARBERS[barber_index]],
                marker,
            ),
        )

    conn.execute(
        """
        INSERT INTO fichas_sinuca (
            data, quantidade, valor_unitario, forma_pagamento, ativo
        )
        SELECT ?, ?, ?, ?, 1
        WHERE NOT EXISTS (
            SELECT 1 FROM fichas_sinuca WHERE data = ? AND quantidade = ?
                AND valor_unitario = ? AND forma_pagamento = ?
        )
        """,
        (
            date.today().isoformat(), 3, 2.0, "Dinheiro",
            date.today().isoformat(), 3, 2.0, "Dinheiro",
        ),
    )


def create_test_database(database_path=DEFAULT_TEST_DB):
    """Create schema and add missing fixtures without deleting existing rows."""
    path = Path(database_path).expanduser().resolve()
    if path == Path(db_manager.DB_PATH).resolve():
        raise ValueError("O banco de teste não pode ser o banco ativo do aplicativo.")
    path.parent.mkdir(parents=True, exist_ok=True)

    original_db_path = db_manager.DB_PATH
    db_manager.DB_PATH = str(path)
    try:
        db_manager.init_database(allow_plaintext=True)
        conn = db_manager.get_connection(
            auto_backup=False, allow_plaintext=True
        )
        try:
            conn.execute("BEGIN IMMEDIATE")
            barbers = conn.execute(
                "SELECT id, nome FROM barbeiros ORDER BY id"
            ).fetchall()
            test_barber_names = {name for _, name in barbers} & set(TEST_BARBERS)
            default_barber = next(
                ((barber_id, name) for barber_id, name in barbers if name == "Barbeiro 1"),
                None,
            )
            if default_barber and not test_barber_names:
                conn.execute(
                    "UPDATE barbeiros SET nome = ? WHERE id = ?",
                    (TEST_BARBERS[0], default_barber[0]),
                )
                test_barber_names.add(TEST_BARBERS[0])

            for name in TEST_BARBERS:
                if name not in test_barber_names:
                    conn.execute(
                        "INSERT INTO barbeiros (nome, ativo) VALUES (?, 1)", (name,)
                    )

            for name in TEST_CLIENTS:
                if not conn.execute(
                    "SELECT 1 FROM clientes WHERE nome = ?", (name,)
                ).fetchone():
                    conn.execute(
                        "INSERT INTO clientes (nome, telefone) VALUES (?, NULL)",
                        (name,),
                    )
            _insert_demo_workflows(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    finally:
        db_manager.DB_PATH = original_db_path

    return path


def main():
    path = create_test_database()
    print(f"Banco de teste criado/atualizado: {path}")
    print(
        f"Cadastros fictícios: {len(TEST_CLIENTS)} clientes e "
        f"{len(TEST_BARBERS)} barbeiros."
    )
    print("Fluxos fictícios: planos, atendimentos, pagamentos, agenda e pendências.")


if __name__ == "__main__":
    main()
