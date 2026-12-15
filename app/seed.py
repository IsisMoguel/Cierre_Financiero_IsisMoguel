from datetime import date
from decimal import Decimal

from sqlalchemy import select, func
from pwdlib import PasswordHash

from app.database import Base, engine, SessionLocal

from app.models import (
    Company,
    User,
    Permission,
    UserPermission,
    Account,
    Transaction
)


password_hash = PasswordHash.recommended()


def seed_database():

    # Crear las tablas si todavía no existen
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:

        # Evitar repetir los datos iniciales
        existing = db.scalar(
            select(func.count()).select_from(Company)
        )

        if existing:
            print("La base de datos ya contiene datos. No se repite la semilla.")
            return

        try:

            # EMPRESAS
            company_a = Company(
                name="Empresa A",
                code="A"
            )

            company_b = Company(
                name="Empresa B",
                code="B"
            )

            db.add_all([company_a, company_b])
            db.flush()

            # PERMISOS
            permissions = {
                "accounts.read": "Consultar cuentas",
                "transactions.read": "Consultar movimientos",
                "transactions.write": "Registrar movimientos"
            }

            permission_objects = {}

            for code, description in permissions.items():

                permission = Permission(
                    code=code,
                    description=description
                )

                db.add(permission)
                permission_objects[code] = permission

            db.flush()

            # USUARIOS
            demo_password = "Demo123!"

            ana = User(
                name="Ana",
                email="ana@empresa-a.test",
                password_hash=password_hash.hash(demo_password),
                role="Administrador",
                company_id=company_a.id
            )

            carlos = User(
                name="Carlos",
                email="carlos@empresa-a.test",
                password_hash=password_hash.hash(demo_password),
                role="Consulta",
                company_id=company_a.id
            )

            beatriz = User(
                name="Beatriz",
                email="beatriz@empresa-b.test",
                password_hash=password_hash.hash(demo_password),
                role="Administrador",
                company_id=company_b.id
            )

            db.add_all([ana, carlos, beatriz])
            db.flush()

            # ASIGNAR PERMISOS
            admin_permissions = [
                "accounts.read",
                "transactions.read",
                "transactions.write"
            ]

            read_permissions = [
                "accounts.read",
                "transactions.read"
            ]

            for user, codes in [
                (ana, admin_permissions),
                (carlos, read_permissions),
                (beatriz, admin_permissions)
            ]:

                for code in codes:

                    db.add(
                        UserPermission(
                            user_id=user.id,
                            permission_id=permission_objects[code].id
                        )
                    )

            # CUENTAS EMPRESA A
            banco = Account(
                name="Banco",
                opening_balance=Decimal("1000.00"),
                company_id=company_a.id,
                active=True
            )

            caja = Account(
                name="Caja",
                opening_balance=Decimal("100.00"),
                company_id=company_a.id,
                active=True
            )

            ahorro = Account(
                name="Ahorro",
                opening_balance=Decimal("0.00"),
                company_id=company_a.id,
                active=True
            )

            cerrada = Account(
                name="Cerrada",
                opening_balance=Decimal("300.00"),
                company_id=company_a.id,
                active=False
            )

            # CUENTA EMPRESA B
            privada = Account(
                name="Privada",
                opening_balance=Decimal("5000.00"),
                company_id=company_b.id,
                active=True
            )

            db.add_all([
                banco,
                caja,
                ahorro,
                cerrada,
                privada
            ])

            db.flush()

            # MOVIMIENTOS DEL BANCO
            movements = [

                Transaction(
                    account_id=banco.id,
                    transaction_date=date(2026, 10, 31),
                    transaction_type="INCOME",
                    amount=Decimal("200.00"),
                    description="Ingreso de octubre",
                    active=True
                ),

                Transaction(
                    account_id=banco.id,
                    transaction_date=date(2026, 11, 1),
                    transaction_type="INCOME",
                    amount=Decimal("300.00"),
                    description="Ingreso bancario",
                    active=True
                ),

                Transaction(
                    account_id=banco.id,
                    transaction_date=date(2026, 11, 2),
                    transaction_type="EXPENSE",
                    amount=Decimal("100.00"),
                    description="Pago bancario",
                    active=True
                ),

                Transaction(
                    account_id=banco.id,
                    transaction_date=date(2026, 11, 3),
                    transaction_type="INCOME",
                    amount=Decimal("9999.00"),
                    description="Movimiento inactivo",
                    active=False
                ),

                Transaction(
                    account_id=banco.id,
                    transaction_date=date(2026, 11, 4),
                    transaction_type="INCOME",
                    amount=Decimal("50.00"),
                    description="Ingreso adicional",
                    active=True
                ),

                # MOVIMIENTO DE CAJA
                Transaction(
                    account_id=caja.id,
                    transaction_date=date(2026, 11, 2),
                    transaction_type="EXPENSE",
                    amount=Decimal("150.00"),
                    description="Pago de caja",
                    active=True
                ),

                # MOVIMIENTO DE PRIVADA
                Transaction(
                    account_id=privada.id,
                    transaction_date=date(2026, 11, 2),
                    transaction_type="INCOME",
                    amount=Decimal("2500.00"),
                    description="Ingreso empresa B",
                    active=True
                )
            ]

            db.add_all(movements)

            # GUARDAR TODA LA SEMILLA
            db.commit()

            print("Semilla cargada correctamente.")
            print("Empresas: 2")
            print("Usuarios: 3")
            print("Cuentas: 5")
            print("Movimientos: 7")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    seed_database()