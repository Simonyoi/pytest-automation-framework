from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import messages
from ..database import get_db
from ..errors import ApiError
from ..models import Coupon, CouponType
from ..responses import Pagination, page_data, pagination_params, success
from ..schemas import (
    ApiResponse,
    CouponCreate,
    CouponOut,
    CouponStatusUpdate,
    CouponUpdate,
    PaginatedData,
)
from ..security import idempotency_guard, require_authenticated, require_writer
from ..validation import ensure_safe_search

router = APIRouter(prefix="/coupons", tags=["优惠券"])

SortField = Literal["created_at", "expire_at", "code", "value"]


def _get_or_404(db: Session, coupon_id: int) -> Coupon:
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise ApiError(404, messages.COUPON_NOT_FOUND)
    return coupon


def _validate_coupon_values(
    coupon_type: CouponType, threshold: int, value: int
) -> None:
    if coupon_type == CouponType.DISCOUNT and not (1 <= value <= 99):
        raise ApiError(422, messages.COUPON_DISCOUNT_VALUE_INVALID)
    if coupon_type == CouponType.FULL_REDUCTION and value >= threshold:
        raise ApiError(422, messages.COUPON_FULL_REDUCTION_VALUE_INVALID)


@router.get(
    "",
    response_model=ApiResponse[PaginatedData[CouponOut]],
    summary="优惠券分页列表",
    dependencies=[Depends(require_authenticated)],
)
def list_coupons(
    q: str | None = Query(default=None, max_length=100),
    type: CouponType | None = None,
    enabled: bool | None = None,
    sort_by: SortField = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    pagination: Pagination = Depends(pagination_params),
    db: Session = Depends(get_db),
):
    q = ensure_safe_search(q, "优惠券编码")
    conditions = []
    if q:
        conditions.append(Coupon.code.ilike(f"%{q.upper()}%"))
    if type is not None:
        conditions.append(Coupon.type == type)
    if enabled is not None:
        conditions.append(Coupon.enabled == enabled)

    total = int(db.scalar(select(func.count()).select_from(Coupon).where(*conditions)) or 0)
    order_column = {
        "created_at": Coupon.created_at,
        "expire_at": Coupon.expire_at,
        "code": Coupon.code,
        "value": Coupon.value,
    }[sort_by]
    order_clause = order_column.asc() if sort_order == "asc" else order_column.desc()
    coupons = db.scalars(
        select(Coupon)
        .where(*conditions)
        .order_by(order_clause, Coupon.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return success(
        page_data(
            [CouponOut.model_validate(coupon).model_dump() for coupon in coupons],
            total,
            pagination.page,
            pagination.page_size,
        )
    )


@router.get(
    "/{coupon_id}",
    response_model=ApiResponse[CouponOut],
    summary="优惠券详情",
    dependencies=[Depends(require_authenticated)],
)
def get_coupon(coupon_id: int, db: Session = Depends(get_db)):
    return success(CouponOut.model_validate(_get_or_404(db, coupon_id)).model_dump())


@router.post(
    "",
    response_model=ApiResponse[CouponOut],
    status_code=201,
    summary="新增优惠券（编码冲突 409）",
)
def create_coupon(
    payload: CouponCreate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
    _idempotency: str | None = Depends(idempotency_guard),
):
    if db.scalar(select(Coupon.id).where(Coupon.code == payload.code)) is not None:
        raise ApiError(409, messages.COUPON_CODE_EXISTS)
    coupon = Coupon(**payload.model_dump())
    db.add(coupon)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.COUPON_CODE_EXISTS) from exc
    db.refresh(coupon)
    return success(CouponOut.model_validate(coupon).model_dump(), messages.COUPON_CREATED)


@router.patch(
    "/{coupon_id}",
    response_model=ApiResponse[CouponOut],
    summary="编辑优惠券",
)
def update_coupon(
    coupon_id: int,
    payload: CouponUpdate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    coupon = _get_or_404(db, coupon_id)
    data = payload.model_dump(exclude_unset=True)
    merged_type = data.get("type", coupon.type)
    merged_threshold = data.get("threshold", coupon.threshold)
    merged_value = data.get("value", coupon.value)
    _validate_coupon_values(merged_type, merged_threshold, merged_value)

    if "code" in data and data["code"] is not None and data["code"] != coupon.code:
        duplicate = db.scalar(
            select(Coupon.id).where(Coupon.code == data["code"], Coupon.id != coupon.id)
        )
        if duplicate is not None:
            raise ApiError(409, messages.COUPON_CODE_EXISTS)
    for field in ("code", "type", "threshold", "value", "expire_at", "enabled"):
        if field in data and data[field] is not None:
            setattr(coupon, field, data[field])
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.COUPON_CODE_EXISTS) from exc
    db.refresh(coupon)
    return success(CouponOut.model_validate(coupon).model_dump(), messages.COUPON_UPDATED)


@router.patch(
    "/{coupon_id}/status",
    response_model=ApiResponse[CouponOut],
    summary="启用 / 停用优惠券",
)
def update_coupon_status(
    coupon_id: int,
    payload: CouponStatusUpdate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    coupon = _get_or_404(db, coupon_id)
    coupon.enabled = payload.enabled
    db.commit()
    db.refresh(coupon)
    return success(
        CouponOut.model_validate(coupon).model_dump(), messages.COUPON_STATUS_UPDATED
    )


@router.delete(
    "/{coupon_id}",
    response_model=ApiResponse[dict],
    summary="删除优惠券",
)
def delete_coupon(
    coupon_id: int,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    coupon = _get_or_404(db, coupon_id)
    db.delete(coupon)
    db.commit()
    return success({"id": coupon_id, "deleted": True}, messages.COUPON_DELETED)
