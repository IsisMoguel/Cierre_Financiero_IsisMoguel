import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app import main
from app.models import (
    Company,
    User,
    Permission,
    UserPermission,
    Account,
    Transaction,
)
from app.auth import password_hash


@pytest.fixture
def test_environment(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    # Empresas
    company_a = Company(name="Empresa A", code="A")
    company_b = Company(name="Empresa B", code="B")
    db.add_all([company_a, company_b])
    db.flush()

    # Permisos
    permissions = {
        "accounts.read": Permission(
            code="accounts.read",
            description="Consultar cuentas",
        ),
        "transactions.read": Permission(
            code="transactions.read",
            description="Consultar movimientos",
        ),
        "transactions.write": Permission(
            code="transactions.write",
            description="Registrar movimientos",
        ),
    }

    db.add_all(permissions.values())
    db.flush()

    # Usuarios
    ana = User(
        name="Ana",
        email="ana@test.com",
        password_hash=password_hash.hash("Demo123!"),
        role="Administrador",
        company_id=company_a.id,
        active=True,
    )

    carlos = User(
        name="Carlos",
        email="carlos@test.com",
        password_hash=password_hash.hash("Demo123!"),
        role="Consulta",
        company_id=company_a.id,
        active=True,
    )

    beatriz = User(
        name="Beatriz",
        email="beatriz@test.com",
        password_hash=password_hash.hash("Demo123!"),
        role="Administrador",
        company_id=company_b.id,
        active=True,
    )

    db.add_all([ana, carlos, beatriz])
    db.flush()

    # Asignación de permisos
    for permission in permissions.values():
        db.add(UserPermission(user_id=ana.id, permission_id=permission.id))
        db.add(UserPermission(user_id=beatriz.id, permission_id=permission.id))

    db.add(UserPermission(
        user_id=carlos.id,
        permission_id=permissions["accounts.read"].id,
    ))
    db.add(UserPermission(
        user_id=carlos.id,
        permission_id=permissions["transactions.read"].id,
    ))

    # Cuentas
    banco = Account(
        name="Banco A",
        opening_balance=1000,
        company_id=company_a.id,
        active=True,
    )

    cerrada = Account(
        name="Cerrada A",
        opening_balance=300,
        company_id=company_a.id,
        active=False,
    )

    privada = Account(
        name="Privada B",
        opening_balance=5000,
        company_id=company_b.id,
        active=True,
    )

    db.add_all([banco, cerrada, privada])
    db.flush()

    # Movimientos iniciales de prueba
    db.add_all([
        Transaction(
            account_id=banco.id,
            transaction_date=__import__("datetime").date(2026, 11, 1),
            transaction_type="INCOME",
            amount=200,
            description="Ingreso de prueba",
            active=True,
        ),
        Transaction(
            account_id=banco.id,
            transaction_date=__import__("datetime").date(2026, 11, 3),
            transaction_type="INCOME",
            amount=9999,
            description="Movimiento inactivo",
            active=False,
        ),
    ])

    db.commit()

    ids = {
        "ana": ana.id,
        "carlos": carlos.id,
        "beatriz": beatriz.id,
        "banco": banco.id,
        "cerrada": cerrada.id,
        "privada": privada.id,
    }

    db.close()

    # Evitar que el inicio de pruebas ejecute la semilla de MySQL.
    monkeypatch.setattr(main, "seed_database", lambda: None)
    monkeypatch.setattr(main, "SessionLocal", TestingSessionLocal)

    with TestClient(main.app) as client:
        yield client, TestingSessionLocal, ids

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def client(test_environment):
    return test_environment[0]


@pytest.fixture
def db_factory(test_environment):
    return test_environment[1]


@pytest.fixture
def ids(test_environment):
    return test_environment[2]


@pytest.fixture
def token_ana(client):
    response = client.post(
        "/graphql",
        json={
            "query": """
                mutation {
                    login(email: "ana@test.com", password: "Demo123!") {
                        accessToken
                    }
                }
            """
        },
    )

    return response.json()["data"]["login"]["accessToken"]


@pytest.fixture
def token_carlos(client):
    response = client.post(
        "/graphql",
        json={
            "query": """
                mutation {
                    login(email: "carlos@test.com", password: "Demo123!") {
                        accessToken
                    }
                }
            """
        },
    )

    return response.json()["data"]["login"]["accessToken"]


@pytest.fixture
def token_beatriz(client):
    response = client.post(
        "/graphql",
        json={
            "query": """
                mutation {
                    login(email: "beatriz@test.com", password: "Demo123!") {
                        accessToken
                    }
                }
            """
        },
    )

    return response.json()["data"]["login"]["accessToken"]