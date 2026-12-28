"""Authentication, password hashing, JWT tokens, and RBAC dependencies."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from uuid import UUID

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from database.models import HospitalStaff, Patient, Role
from mediflow_shared.rbac import permissions_for

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    account_id: UUID
    account_type: str  # "PATIENT" | "STAFF"
    role: str
    email: str
    full_name: str
    permissions: frozenset[str]


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


def _require_jwt_secret() -> str:
    secret = settings.jwt_secret
    if not secret or len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET must be configured and at least 32 characters long before signing or verifying tokens."
        )
    return secret


def create_access_token(
    *,
    account_id: UUID,
    account_type: str,
    role: str,
    email: str,
    full_name: str,
    expires_minutes: int | None = None,
) -> str:
    secret = _require_jwt_secret()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes or settings.access_token_minutes)
    payload = {
        "sub": str(account_id),
        "account_type": account_type,
        "role": role,
        "email": email,
        "full_name": full_name,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    secret = _require_jwt_secret()
    try:
        return jwt.decode(token, secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(credentials.credentials)
    sub = payload.get("sub")
    account_type = payload.get("account_type")
    role = payload.get("role")
    if not sub or not account_type or not role:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token")

    try:
        account_uuid = UUID(sub)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid subject") from exc

    if account_type == "PATIENT":
        patient = db.get(Patient, account_uuid)
        if patient is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found")
        perms = permissions_for("PATIENT")
        return CurrentUser(
            account_id=patient.id,
            account_type="PATIENT",
            role="PATIENT",
            email=patient.email,
            full_name=patient.full_name,
            permissions=perms,
        )

    if account_type == "STAFF":
        staff = db.get(HospitalStaff, account_uuid)
        if staff is None or not staff.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Staff account inactive or missing")
        role_row = db.get(Role, staff.role_id)
        if role_row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Role not found")
        perms = permissions_for(role_row.name)
        return CurrentUser(
            account_id=staff.id,
            account_type="STAFF",
            role=role_row.name,
            email=staff.email,
            full_name=staff.full_name,
            permissions=perms,
        )

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown account type")


def require_permission(permission: str):
    """FastAPI dependency enforcing a specific permission from mediflow_shared.rbac."""

    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if permission not in user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return user

    return _checker


def require_staff(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.account_type != "STAFF":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hospital staff access required",
        )
    return user
