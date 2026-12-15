from enum import Enum
from sqlalchemy.exc import IntegrityError

from datetime import date, timedelta
from decimal import Decimal

import strawberry
from fastapi import HTTPException
from sqlalchemy import select
from strawberry.types import Info

from app.auth import (
    create_access_token,
    verify_password,
    get_authenticated_user,
    require_permission,
    JWT_EXPIRE_MINUTES,
)
from app.models import User, Permission, UserPermission, Account, Transaction


# ---------- Tipos GraphQL ----------

@strawberry.type
class UserType:
    id: int
    name: str
    email: str
    role: str
    company_name: str
    permissions: list[str]


@strawberry.type
class LoginPayload:
    access_token: str
    token_type: str
    expires_in: int
    user: UserType


@strawberry.type
class AccountType:
    id: int
    name: str
    opening_balance: str


@strawberry.type
class DailyFinancialType:
    day: date
    income: str
    expense: str
    net: str
    closing_balance: str


@strawberry.type
class AccountFinancialSeriesType:
    account_id: int
    account_name: str
    from_date: date
    to_date: date
    opening_balance: str
    total_income: str
    total_expense: str
    closing_balance: str
    days: list[DailyFinancialType]

@strawberry.enum
class TransactionType(Enum):
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"


@strawberry.type
class TransactionResult:
    id: int
    account_id: int
    date: date
    type: str
    amount: str


# ---------- Funciones auxiliares ----------

def money(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), ".2f")


def convert_user(user, db):
    permissions = db.scalars(
        select(Permission.code)
        .join(
            UserPermission,
            UserPermission.permission_id == Permission.id
        )
        .where(UserPermission.user_id == user.id)
    ).all()

    return UserType(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        company_name=user.company.name,
        permissions=list(permissions),
    )


def authenticated_user(info: Info):
    db = info.context["db"]
    authorization = info.context["authorization"]
    return get_authenticated_user(db, authorization)


def get_available_account(db, user, account_id: int):
    account = db.scalar(
        select(Account).where(
            Account.id == account_id,
            Account.company_id == user.company_id,
            Account.active.is_(True),
        )
    )

    if account is None:
        raise HTTPException(
            status_code=404,
            detail="Cuenta no disponible"
        )

    return account


# ---------- Consultas ----------

@strawberry.type
class Query:

    @strawberry.field
    def viewer(self, info: Info) -> UserType:
        db = info.context["db"]
        user = authenticated_user(info)
        return convert_user(user, db)

    @strawberry.field
    def accounts(self, info: Info) -> list[AccountType]:
        db = info.context["db"]
        user = authenticated_user(info)

        require_permission(db, user, "accounts.read")

        accounts = db.scalars(
            select(Account).where(
                Account.company_id == user.company_id,
                Account.active.is_(True),
            ).order_by(Account.id)
        ).all()

        return [
            AccountType(
                id=account.id,
                name=account.name,
                opening_balance=money(
                    Decimal(account.opening_balance)
                ),
            )
            for account in accounts
        ]

    @strawberry.field
    def account_financial_series(
        self,
        info: Info,
        account_id: int,
        from_date: date,
        to_date: date,
    ) -> AccountFinancialSeriesType:

        db = info.context["db"]
        user = authenticated_user(info)

        require_permission(db, user, "accounts.read")
        require_permission(db, user, "transactions.read")

        if from_date > to_date:
            raise HTTPException(
                status_code=400,
                detail="El período no es válido"
            )

        account = get_available_account(db, user, account_id)

        # Movimientos activos anteriores al período.
        previous_transactions = db.scalars(
            select(Transaction).where(
                Transaction.account_id == account.id,
                Transaction.active.is_(True),
                Transaction.transaction_date < from_date,
            )
        ).all()

        opening_balance = Decimal(account.opening_balance)

        for transaction in previous_transactions:
            amount = Decimal(transaction.amount)

            if transaction.transaction_type.upper() == "INCOME":
                opening_balance += amount
            else:
                opening_balance -= amount

        # Movimientos activos dentro del período, incluidas ambas fechas.
        period_transactions = db.scalars(
            select(Transaction).where(
                Transaction.account_id == account.id,
                Transaction.active.is_(True),
                Transaction.transaction_date >= from_date,
                Transaction.transaction_date <= to_date,
            ).order_by(Transaction.transaction_date)
        ).all()

        daily_totals = {}

        for transaction in period_transactions:
            movement_date = transaction.transaction_date

            if movement_date not in daily_totals:
                daily_totals[movement_date] = {
                    "income": Decimal("0.00"),
                    "expense": Decimal("0.00"),
                }

            amount = Decimal(transaction.amount)

            if transaction.transaction_type.upper() == "INCOME":
                daily_totals[movement_date]["income"] += amount
            else:
                daily_totals[movement_date]["expense"] += amount

        total_income = Decimal("0.00")
        total_expense = Decimal("0.00")
        running_balance = opening_balance
        days = []

        current_day = from_date

        while current_day <= to_date:
            totals = daily_totals.get(
                current_day,
                {
                    "income": Decimal("0.00"),
                    "expense": Decimal("0.00"),
                }
            )

            income = totals["income"]
            expense = totals["expense"]
            net = income - expense

            total_income += income
            total_expense += expense
            running_balance += net

            days.append(
                DailyFinancialType(
                    day=current_day,
                    income=money(income),
                    expense=money(expense),
                    net=money(net),
                    closing_balance=money(running_balance),
                )
            )

            current_day += timedelta(days=1)

        return AccountFinancialSeriesType(
            account_id=account.id,
            account_name=account.name,
            from_date=from_date,
            to_date=to_date,
            opening_balance=money(opening_balance),
            total_income=money(total_income),
            total_expense=money(total_expense),
            closing_balance=money(running_balance),
            days=days,
        )


# ---------- Mutaciones ----------

@strawberry.type
class Mutation:

    @strawberry.mutation
    def login(
        self,
        info: Info,
        email: str,
        password: str
    ) -> LoginPayload:

        db = info.context["db"]

        user = db.scalar(
            select(User).where(
                User.email == email.lower().strip(),
                User.active.is_(True)
            )
        )

        if not user or not verify_password(
            password,
            user.password_hash
        ):
            raise HTTPException(
                status_code=401,
                detail="Credenciales incorrectas"
            )

        token = create_access_token(user.id)

        return LoginPayload(
            access_token=token,
            token_type="Bearer",
            expires_in=JWT_EXPIRE_MINUTES * 60,
            user=convert_user(user, db),
        )

    @strawberry.mutation
    def create_transaction(
        self,
        info: Info,
        account_id: int,
        date: date,
        type: TransactionType,
        amount: str,
        idempotency_key: str,
    ) -> TransactionResult:

        db = info.context["db"]

        # 1. Autenticación y permisos
        user = authenticated_user(info)
        require_permission(db, user, "transactions.write")

        # 2. Validar que la cuenta esté activa y pertenezca
        # a la empresa del usuario.
        account = get_available_account(db, user, account_id)

        # 3. Validar clave de idempotencia
        idempotency_key = idempotency_key.strip()

        if not idempotency_key:
            raise HTTPException(
                status_code=400,
                detail="La clave de idempotencia es obligatoria"
            )

        # 4. Validar importe
        try:
            transaction_amount = Decimal(amount).quantize(
                Decimal("0.01")
            )
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="El importe no es válido"
            )

        if not transaction_amount.is_finite() or transaction_amount <= 0:
            raise HTTPException(
                status_code=400,
                detail="El importe debe ser mayor que cero"
            )

        # 5. Normalizar los datos para comparar solicitudes
        transaction_type = type.value

        existing = db.scalar(
            select(Transaction).where(
                Transaction.idempotency_key == idempotency_key
            )
        )

        if existing:
            same_request = (
                existing.account_id == account.id
                and existing.transaction_date == date
                and existing.transaction_type == transaction_type
                and Decimal(existing.amount).quantize(
                    Decimal("0.01")
                ) == transaction_amount
            )

            if same_request:
                return TransactionResult(
                    id=existing.id,
                    account_id=existing.account_id,
                    date=existing.transaction_date,
                    type=existing.transaction_type,
                    amount=money(Decimal(existing.amount)),
                )

            raise HTTPException(
                status_code=409,
                detail="La clave de idempotencia ya fue utilizada con otros datos"
            )

        # 6. Crear el movimiento
        new_transaction = Transaction(
            account_id=account.id,
            transaction_date=date,
            transaction_type=transaction_type,
            amount=transaction_amount,
            description="Movimiento registrado mediante GraphQL",
            active=True,
            idempotency_key=idempotency_key,
        )

        db.add(new_transaction)

        try:
            db.commit()
            db.refresh(new_transaction)

        except IntegrityError:
            # Otra solicitud pudo registrar la misma clave
            # simultáneamente.
            db.rollback()

            existing = db.scalar(
                select(Transaction).where(
                    Transaction.idempotency_key == idempotency_key
                )
            )

            if existing:
                same_request = (
                    existing.account_id == account.id
                    and existing.transaction_date == date
                    and existing.transaction_type == transaction_type
                    and Decimal(existing.amount).quantize(
                        Decimal("0.01")
                    ) == transaction_amount
                )

                if same_request:
                    return TransactionResult(
                        id=existing.id,
                        account_id=existing.account_id,
                        date=existing.transaction_date,
                        type=existing.transaction_type,
                        amount=money(Decimal(existing.amount)),
                    )

                raise HTTPException(
                    status_code=409,
                    detail="La clave de idempotencia ya fue utilizada con otros datos"
                )

            raise

        # 7. Devolver el movimiento creado
        return TransactionResult(
            id=new_transaction.id,
            account_id=new_transaction.account_id,
            date=new_transaction.transaction_date,
            type=new_transaction.transaction_type,
            amount=money(Decimal(new_transaction.amount)),
        )


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation
)