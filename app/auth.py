import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import HTTPException
from pwdlib import PasswordHash
from sqlalchemy import select

from app.models import User

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

if not JWT_SECRET or JWT_SECRET == "CAMBIAR_POR_UN_SECRETO_LARGO_Y_ALEATORIO":
    raise RuntimeError("Configura un JWT_SECRET seguro en el archivo .env")

password_hash = PasswordHash.recommended()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }

    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_authenticated_user(db, authorization: str | None):
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="No autorizado"
        )

    parts = authorization.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="No autorizado"
        )

    token = parts[1]

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = int(payload["sub"])

    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="No autorizado"
        )

    user = db.scalar(
        select(User).where(
            User.id == user_id,
            User.active.is_(True)
        )
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="No autorizado"
        )

    return user


def require_permission(db, user, permission_code: str):
    from app.models import Permission, UserPermission

    permission = db.scalar(
        select(Permission.id)
        .join(
            UserPermission,
            UserPermission.permission_id == Permission.id
        )
        .where(
            UserPermission.user_id == user.id,
            Permission.code == permission_code
        )
    )

    if permission is None:
        raise HTTPException(
            status_code=403,
            detail="Permiso insuficiente"
        )

    return True