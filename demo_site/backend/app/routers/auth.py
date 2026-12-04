from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import messages
from ..config import Settings, get_app_settings
from ..database import get_db
from ..errors import ApiError
from ..models import User, UserRole, UserStatus
from ..responses import success
from ..schemas import (
    ApiResponse,
    AuthData,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    UserOut,
)
from ..security import (
    access_token_ttl_seconds,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    is_token_revoked,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["认证"])


def _auth_data(user: User, settings: Settings) -> AuthData:
    access_token, _ = create_access_token(user, settings)
    refresh_token, _ = create_refresh_token(user, settings)
    return AuthData(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=access_token_ttl_seconds(settings),
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register",
    response_model=ApiResponse[AuthData],
    status_code=201,
    summary="注册（默认 VIEWER 角色）",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
):
    email = str(payload.email).lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ApiError(409, messages.AUTH_EMAIL_EXISTS)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname,
        role=UserRole.VIEWER,
        status=UserStatus.ACTIVE,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.AUTH_EMAIL_EXISTS) from exc
    db.refresh(user)
    return success(_auth_data(user, settings).model_dump(), messages.AUTH_REGISTER_SUCCESS)


@router.post("/login", response_model=ApiResponse[AuthData], summary="登录")
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
):
    if (
        settings.test_mode_active
        and payload.code is not None
        and payload.code != settings.fixed_verification_code
    ):
        raise ApiError(422, messages.AUTH_VERIFICATION_CODE_INVALID)
    email = str(payload.email).lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise ApiError(401, messages.AUTH_INVALID_CREDENTIALS)
    if user.status == UserStatus.DISABLED:
        raise ApiError(403, messages.AUTH_ACCOUNT_DISABLED)
    return success(_auth_data(user, settings).model_dump(), messages.AUTH_LOGIN_SUCCESS)


@router.post("/refresh", response_model=ApiResponse[AuthData], summary="刷新访问令牌")
def refresh_token(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
):
    token_payload = decode_token(payload.refresh_token, "refresh", settings)
    if is_token_revoked(db, token_payload.jti):
        raise ApiError(401, messages.AUTH_REFRESH_INVALID)
    user = db.get(User, token_payload.user_id)
    if user is None:
        raise ApiError(401, messages.AUTH_REFRESH_INVALID)
    if token_payload.token_version != user.token_version:
        raise ApiError(401, messages.AUTH_SESSION_REVOKED)
    if user.status == UserStatus.DISABLED:
        raise ApiError(401, messages.AUTH_ACCOUNT_DISABLED)
    # Rotation: the old refresh token is immediately invalid.
    revoke_token(db, token_payload)
    db.commit()
    return success(_auth_data(user, settings).model_dump(), messages.OK)


@router.post("/logout", response_model=ApiResponse[None], summary="登出并吊销令牌")
def logout(
    request: Request,
    payload: LogoutRequest | None = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    current_user: User = Depends(get_current_user),
):
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        try:
            access_payload = decode_token(authorization[7:], "access", settings)
            revoke_token(db, access_payload)
        except ApiError:
            pass
    refresh_token = payload.refresh_token if payload is not None else None
    if refresh_token:
        try:
            refresh_payload = decode_token(refresh_token, "refresh", settings)
            if refresh_payload.user_id == current_user.id:
                revoke_token(db, refresh_payload)
        except ApiError:
            pass
    db.commit()
    return success(None, messages.AUTH_LOGOUT_SUCCESS)


@router.get("/me", response_model=ApiResponse[UserOut], summary="当前登录用户")
def me(current_user: User = Depends(get_current_user)):
    return success(UserOut.model_validate(current_user))
