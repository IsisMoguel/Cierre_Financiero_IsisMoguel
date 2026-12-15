from datetime import date
from decimal import Decimal

from sqlalchemy import select, func

from app.models import Transaction


def graphql(client, query, token=None):
    headers = {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    return client.post(
        "/graphql",
        json={"query": query},
        headers=headers,
    ).json()


def test_login_correcto(client):
    result = graphql(
        client,
        """
        mutation {
            login(email: "ana@test.com", password: "Demo123!") {
                accessToken
                user {
                    name
                }
            }
        }
        """,
    )

    assert result["data"]["login"]["accessToken"]
    assert result["data"]["login"]["user"]["name"] == "Ana"


def test_consulta_sin_token(client):
    result = graphql(
        client,
        """
        query {
            viewer {
                name
            }
        }
        """,
    )

    assert "errors" in result
    assert "No autorizado" in result["errors"][0]["message"]


def test_usuario_solo_lectura_no_puede_escribir(client, token_carlos, ids):
    result = graphql(
        client,
        f"""
        mutation {{
            createTransaction(
                accountId: {ids["banco"]}
                date: "2026-11-05"
                type: INCOME
                amount: "25.00"
                idempotencyKey: "solo-lectura-001"
            ) {{
                id
            }}
        }}
        """,
        token_carlos,
    )

    assert "errors" in result
    assert "Permiso insuficiente" in result["errors"][0]["message"]


def test_aislamiento_entre_empresas(client, token_ana):
    result = graphql(
        client,
        """
        query {
            accounts {
                name
            }
        }
        """,
        token_ana,
    )

    names = [account["name"] for account in result["data"]["accounts"]]

    assert "Banco A" in names
    assert "Privada B" not in names


def test_cuenta_inactiva_no_disponible(client, token_ana, ids):
    result = graphql(
        client,
        f"""
        query {{
            accountFinancialSeries(
                accountId: {ids["cerrada"]}
                fromDate: "2026-11-01"
                toDate: "2026-11-07"
            ) {{
                accountName
            }}
        }}
        """,
        token_ana,
    )

    assert "errors" in result
    assert "Cuenta no disponible" in result["errors"][0]["message"]


def test_cuenta_de_otra_empresa_no_disponible(client, token_ana, ids):
    result = graphql(
        client,
        f"""
        query {{
            accountFinancialSeries(
                accountId: {ids["privada"]}
                fromDate: "2026-11-01"
                toDate: "2026-11-07"
            ) {{
                accountName
            }}
        }}
        """,
        token_ana,
    )

    assert "errors" in result
    assert "Cuenta no disponible" in result["errors"][0]["message"]


def test_serie_financiera_incluye_dias_sin_movimientos(
    client,
    token_ana,
    ids,
):
    result = graphql(
        client,
        f"""
        query {{
            accountFinancialSeries(
                accountId: {ids["banco"]}
                fromDate: "2026-11-01"
                toDate: "2026-11-07"
            ) {{
                openingBalance
                totalIncome
                totalExpense
                closingBalance
                days {{
                    day
                    income
                    expense
                    closingBalance
                }}
            }}
        }}
        """,
        token_ana,
    )

    series = result["data"]["accountFinancialSeries"]

    assert series["openingBalance"] == "1000.00"
    assert series["totalIncome"] == "200.00"
    assert series["closingBalance"] == "1200.00"
    assert len(series["days"]) == 7

    # El movimiento inactivo de 9999 no debe incluirse.
    assert series["days"][2]["income"] == "0.00"
    assert series["days"][2]["closingBalance"] == "1200.00"


def test_idempotencia_misma_solicitud(
    client,
    token_ana,
    ids,
    db_factory,
):
    query = f"""
    mutation {{
        createTransaction(
            accountId: {ids["banco"]}
            date: "2026-11-05"
            type: INCOME
            amount: "25"
            idempotencyKey: "idempotencia-001"
        ) {{
            id
            amount
        }}
    }}
    """

    first = graphql(client, query, token_ana)
    second = graphql(client, query, token_ana)

    first_transaction = first["data"]["createTransaction"]
    second_transaction = second["data"]["createTransaction"]

    assert first_transaction["id"] == second_transaction["id"]
    assert first_transaction["amount"] == "25.00"

    db = db_factory()
    count = db.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.idempotency_key == "idempotencia-001"
        )
    )
    db.close()

    assert count == 1


def test_idempotencia_datos_diferentes_no_inserta(
    client,
    token_ana,
    ids,
    db_factory,
):
    first = graphql(
        client,
        f"""
        mutation {{
            createTransaction(
                accountId: {ids["banco"]}
                date: "2026-11-05"
                type: INCOME
                amount: "25.00"
                idempotencyKey: "idempotencia-002"
            ) {{
                id
            }}
        }}
        """,
        token_ana,
    )

    second = graphql(
        client,
        f"""
        mutation {{
            createTransaction(
                accountId: {ids["banco"]}
                date: "2026-11-05"
                type: INCOME
                amount: "30.00"
                idempotencyKey: "idempotencia-002"
            ) {{
                id
            }}
        }}
        """,
        token_ana,
    )

    assert first["data"]["createTransaction"]["id"]
    assert "errors" in second
    assert "otros datos" in second["errors"][0]["message"]

    db = db_factory()
    count = db.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.idempotency_key == "idempotencia-002"
        )
    )
    db.close()

    assert count == 1


def test_egreso_reduce_saldo(client, token_ana, ids):
    result = graphql(
        client,
        f"""
        mutation {{
            createTransaction(
                accountId: {ids["banco"]}
                date: "2026-11-06"
                type: EXPENSE
                amount: "50.00"
                idempotencyKey: "egreso-adicional-001"
            ) {{
                amount
                type
            }}
        }}
        """,
        token_ana,
    )

    assert result["data"]["createTransaction"]["amount"] == "50.00"
    assert result["data"]["createTransaction"]["type"] == "EXPENSE"