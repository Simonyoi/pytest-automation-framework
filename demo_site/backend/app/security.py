from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from . import messages
from .config import Settings, get_app_settings, get_settings
from .database import get_db
from .errors import ApiError
from .models import IdempotencyRecord, TokenBlacklist, User, UserRole, UserStatus
from .timeutils import utcnow

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class TokenPayload:
    sub: str
    role: str
    token_type: str
    jti: str
    exp: datetime
    token_version: int = 0

    @property
    def user_id(self) -> int:
        return int(self.sub)


def _create_token(
    user: User,
    token_type: str,
    expires_delta: timedelta,
    settings: Settings,
) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    payload = {
        "sub": str(user.id),
        "role": user.role.value,
        "type": token_type,
        "jti": uuid.uuid4().hex,
        "tv": user.token_version,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at.replace(tzinfo=None)


def access_token_ttl_seconds(settings: Settings) -> int:
    """60s in TEST_MODE (so expiry is easy to exercise), otherwise configured minutes."""
    if settings.test_mode_active:
        return settings.test_access_token_seconds
    return settings.access_token_minutes * 60


def create_access_token(user: User, settings: Settings | None = None) -> tuple[str, datetime]:
    settings = settings or get_settings()
    return _create_token(
        user, "access", timedelta(seconds=access_token_ttl_seconds(settings)), settings
    )


def create_refresh_token(user: User, settings: Settings | None = None) -> tuple[str, datetime]:
    settings = settings or get_settings()
    return _create_token(user, "refresh", timedelta(days=settings.refresh_token_days), settings)


def decode_token(token: str, expected_type: str, settings: Settings | None = None) -> TokenPayload:
    settings = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "jti", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(401, messages.AUTH_UNAUTHORIZED) from exc
    except jwt.PyJWTError as exc:
        raise ApiError(401, messages.AUTH_TOKEN_INVALID) from exc

    if payload.get("type") != expected_type:
        raise ApiError(401, messages.AUTH_TOKEN_INVALID)
    try:
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc).replace(
            tzinfo=None
        )
        return TokenPayload(
            sub=str(payload["sub"]),
            role=str(payload.get("role", "")),
            token_type=str(payload["type"]),
            jti=str(payload["jti"]),
            exp=expires_at,
            token_version=int(payload.get("tv", 0) or 0),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError(401, messages.AUTH_TOKEN_INVALID) from exc


def is_token_revoked(db, jti: str) -> bool:
    return db.scalar(select(TokenBlacklist.id).where(TokenBlacklist.jti == jti)) is not None


def revoke_token(db, payload: TokenPayload) -> None:
    if is_token_revoked(db, payload.jti):
        return
    db.add(
        TokenBlacklist(
            jti=payload.jti,
            token_type=payload.token_type,
            user_id=payload.user_id,
            expires_at=payload.exp,
        )
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db=Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, messages.AUTH_UNAUTHORIZED)
    payload = decode_token(credentials.credentials, "access", settings)
    if is_token_revoked(db, payload.jti):
        raise ApiError(401, messages.AUTH_UNAUTHORIZED)
    user = db.get(User, payload.user_id)
    if user is None:
        raise ApiError(401, messages.AUTH_TOKEN_INVALID)
    # A password reset bumps token_version and invalidates every issued token.
    if payload.token_version != user.token_version:
        raise ApiError(401, messages.AUTH_SESSION_REVOKED)
    if user.status == UserStatus.DISABLED:
        raise ApiError(401, messages.AUTH_ACCOUNT_DISABLED)
    return user


def require_roles(*roles: UserRole):
    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, messages.AUTH_FORBIDDEN)
        return user

    return _dependency


require_admin = require_roles(UserRole.ADMIN)
require_writer = require_roles(UserRole.ADMIN, UserRole.OPERATOR)
require_authenticated = get_current_user


def purge_expired_idempotency(db, ttl_hours: int) -> None:
    """Drop replay guards older than the TTL so the table cannot grow forever."""
    if ttl_hours <= 0:
        return
    cutoff = utcnow() - timedelta(hours=ttl_hours)
    db.execute(delete(IdempotencyRecord).where(IdempotencyRecord.created_at < cutoff))


def idempotency_guard(
    request: Request,
    db=Depends(get_db),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_app_settings),
) -> str | None:
    """Reject a repeated Idempotency-Key for the same user **and endpoint**.

    The record is flushed in the same transaction as the create operation.  If
    the operation fails and the transaction rolls back, the key is reusable.
    Concurrent identical keys are caught by the unique constraint.
    """
    key = request.headers.get("Idempotency-Key")
    if key is None or key == "":
        return None
    key = key.strip()
    if len(key) < 8 or len(key) > 128:
        raise ApiError(422, messages.IDEMPOTENCY_KEY_INVALID)
    endpoint = request.url.path[:100]

    purge_expired_idempotency(db, settings.idempotency_ttl_hours)
    exists = db.scalar(
        select(IdempotencyRecord.id).where(
            IdempotencyRecord.user_id == user.id,
            IdempotencyRecord.endpoint == endpoint,
            IdempotencyRecord.key == key,
        )
    )
    if exists is not None:
        raise ApiError(409, messages.DUPLICATE_SUBMIT)
    db.add(
        IdempotencyRecord(
            user_id=user.id,
            key=key,
            endpoint=endpoint,
        )
    )
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.DUPLICATE_SUBMIT) from exc
    return key
