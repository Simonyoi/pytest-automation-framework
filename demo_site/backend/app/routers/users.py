from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import messages
from ..database import get_db
from ..errors import ApiError
from ..models import IdempotencyRecord, User, UserRole, UserStatus
from ..responses import Pagination, page_data, pagination_params, success
from ..schemas import (
    ApiResponse,
    BatchDisableRequest,
    PasswordResetRequest,
    PaginatedData,
    UserCreate,
    UserOut,
    UserStatusUpdate,
    UserUpdate,
)
from ..security import hash_password, idempotency_guard, require_admin
from ..validation import ensure_safe_search

router = APIRouter(prefix="/users", tags=["用户管理"], dependencies=[Depends(require_admin)])

SortField = Literal["created_at", "email", "nickname", "role", "status"]
SortOrder = Literal["asc", "desc"]


def _active_admin_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN, User.status == UserStatus.ACTIVE)
        )
        or 0
    )


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, messages.USER_NOT_FOUND)
    return user


def _guard_last_admin(db: Session, user: User, new_role: UserRole, new_status: UserStatus) -> None:
    is_active_admin = user.role == UserRole.ADMIN and user.status == UserStatus.ACTIVE
    removes_admin = new_role != UserRole.ADMIN or new_status != UserStatus.ACTIVE
    if is_active_admin and removes_admin and _active_admin_count(db) <= 1:
        raise ApiError(409, messages.USER_LAST_ADMIN)


@router.get(
    "",
    response_model=ApiResponse[PaginatedData[UserOut]],
    summary="用户分页列表",
)
def list_users(
    q: str | None = Query(default=None, max_length=100),
    role: UserRole | None = None,
    status: UserStatus | None = None,
    sort_by: SortField = "created_at",
    sort_order: SortOrder = "desc",
    pagination: Pagination = Depends(pagination_params),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = ensure_safe_search(q, "用户搜索关键词")
    conditions = []
    if q:
        like = f"%{q}%"
        conditions.append(or_(User.email.ilike(like), User.nickname.ilike(like)))
    if role is not None:
        conditions.append(User.role == role)
    if status is not None:
        conditions.append(User.status == status)

    total = int(
        db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
    )
    order_column = {
        "created_at": User.created_at,
        "email": User.email,
        "nickname": User.nickname,
        "role": User.role,
        "status": User.status,
    }[sort_by]
    order_clause = order_column.asc() if sort_order == "asc" else order_column.desc()
    users = db.scalars(
        select(User)
        .where(*conditions)
        .order_by(order_clause, User.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return success(
        page_data(
            [UserOut.model_validate(user).model_dump() for user in users],
            total,
            pagination.page,
            pagination.page_size,
        )
    )


@router.get("/{user_id}", response_model=ApiResponse[UserOut], summary="用户详情")
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return success(UserOut.model_validate(_get_user_or_404(db, user_id)).model_dump())


@router.post(
    "",
    response_model=ApiResponse[UserOut],
    status_code=201,
    summary="新增用户",
)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
    _idempotency: str | None = Depends(idempotency_guard),
):
    email = str(payload.email).lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ApiError(409, messages.AUTH_EMAIL_EXISTS)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname,
        role=payload.role,
        status=payload.status,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.AUTH_EMAIL_EXISTS) from exc
    db.refresh(user)
    return success(UserOut.model_validate(user).model_dump(), messages.USER_CREATED)


@router.patch("/{user_id}", response_model=ApiResponse[UserOut], summary="编辑用户")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    user = _get_user_or_404(db, user_id)
    data = payload.model_dump(exclude_unset=True)
    new_role = data.get("role", user.role)
    new_status = data.get("status", user.status)
    if user.id == current_user.id and (
        new_role != current_user.role or new_status != current_user.status
    ):
        raise ApiError(409, messages.USER_SELF_DISABLE_FORBIDDEN)
    _guard_last_admin(db, user, new_role, new_status)

    if "email" in data and data["email"] is not None:
        email = str(data["email"]).lower()
        duplicate = db.scalar(
            select(User.id).where(User.email == email, User.id != user.id)
        )
        if duplicate is not None:
            raise ApiError(409, messages.AUTH_EMAIL_EXISTS)
        user.email = email
    if "nickname" in data and data["nickname"] is not None:
        user.nickname = data["nickname"]
    if "role" in data and data["role"] is not None:
        user.role = data["role"]
    if "status" in data and data["status"] is not None:
        user.status = data["status"]
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.AUTH_EMAIL_EXISTS) from exc
    db.refresh(user)
    return success(UserOut.model_validate(user).model_dump(), messages.USER_UPDATED)


@router.patch(
    "/{user_id}/status",
    response_model=ApiResponse[UserOut],
    summary="禁用 / 启用用户",
)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    user = _get_user_or_404(db, user_id)
    if user.id == current_user.id and payload.status == UserStatus.DISABLED:
        raise ApiError(409, messages.USER_SELF_DISABLE_FORBIDDEN)
    _guard_last_admin(db, user, user.role, payload.status)
    user.status = payload.status
    db.commit()
    db.refresh(user)
    return success(UserOut.model_validate(user).model_dump(), messages.USER_STATUS_UPDATED)


@router.post(
    "/{user_id}/reset-password",
    response_model=ApiResponse[None],
    summary="重置用户密码",
)
def reset_password(
    user_id: int,
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    user = _get_user_or_404(db, user_id)
    user.password_hash = hash_password(payload.new_password)
    # Bump the version so every token issued before the reset is rejected.
    user.token_version = int(user.token_version or 0) + 1
    db.commit()
    return success(None, messages.USER_PASSWORD_RESET)


@router.post(
    "/batch-disable",
    response_model=ApiResponse[dict],
    summary="批量禁用用户",
)
def batch_disable(
    payload: BatchDisableRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
    _idempotency: str | None = Depends(idempotency_guard),
):
    ids = sorted(set(payload.ids))
    if current_user.id in ids:
        raise ApiError(409, messages.USER_SELF_DISABLE_FORBIDDEN)
    users = db.scalars(select(User).where(User.id.in_(ids))).all()
    selected_active_admins = [
        user for user in users if user.role == UserRole.ADMIN and user.status == UserStatus.ACTIVE
    ]
    if selected_active_admins and _active_admin_count(db) <= len(selected_active_admins):
        raise ApiError(409, messages.USER_LAST_ADMIN)
    disabled = 0
    for user in users:
        if user.status != UserStatus.DISABLED:
            user.status = UserStatus.DISABLED
            disabled += 1
    db.commit()
    return success({"disabled_count": disabled}, messages.USER_BATCH_DISABLED)
