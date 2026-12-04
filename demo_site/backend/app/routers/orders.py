from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from .. import messages
from ..database import get_db
from ..errors import ApiError
from ..models import Order, OrderItem, OrderStatus, Product, ProductStatus, User, UserRole, UserStatus
from ..responses import Pagination, page_data, pagination_params, success
from ..schemas import (
    ApiResponse,
    OrderCreate,
    OrderOut,
    OrderRefundRequest,
    OrderStatusUpdate,
    PaginatedData,
)
from ..security import idempotency_guard, require_admin, require_authenticated, require_writer
from ..timeutils import day_bounds_utc, utcnow
from ..validation import ORDER_NO_RE

router = APIRouter(prefix="/orders", tags=["订单"])

SortField = Literal["created_at", "total_amount", "order_no"]

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING_PAID: {OrderStatus.PAID},
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.REFUNDED},
    OrderStatus.SHIPPED: {OrderStatus.COMPLETED, OrderStatus.REFUNDED},
    OrderStatus.COMPLETED: {OrderStatus.REFUNDED},
    OrderStatus.REFUNDED: set(),
}
DATE_RANGE_ERROR = messages.DATE_RANGE_INVALID


def _order_query():
    return select(Order).options(
        selectinload(Order.user),
        selectinload(Order.items).selectinload(OrderItem.product),
    )


def _get_order_or_404(db: Session, order_id: int) -> Order:
    order = db.scalar(_order_query().where(Order.id == order_id))
    if order is None:
        raise ApiError(404, messages.ORDER_NOT_FOUND)
    return order


def _ensure_can_manage(user: User, order: Order) -> None:
    """OPERATOR must not mutate orders that belong to an ADMIN account."""
    if user.role == UserRole.ADMIN:
        return
    owner = order.user
    if owner is not None and owner.role == UserRole.ADMIN:
        raise ApiError(403, messages.ORDER_OWNER_ADMIN_FORBIDDEN)


def _restore_stock(db: Session, order: Order) -> None:
    for item in order.items:
        db.execute(
            update(Product)
            .where(Product.id == item.product_id)
            .values(stock=Product.stock + item.quantity)
        )


def _apply_transition(db: Session, order: Order, new_status: OrderStatus) -> None:
    """Move the order forward with a compare-and-set so concurrent requests cannot
    both pass the state machine."""
    if new_status == order.status:
        raise ApiError(409, messages.ORDER_STATUS_UNCHANGED)
    if new_status not in ALLOWED_TRANSITIONS[order.status]:
        raise ApiError(
            422,
            f"{messages.ORDER_INVALID_TRANSITION}: {order.status.value} -> {new_status.value}",
        )

    previous = order.status
    result = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == previous)
        .values(status=new_status)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise ApiError(409, messages.ORDER_STATE_CONFLICT)

    if new_status == OrderStatus.REFUNDED:
        _restore_stock(db, order)
    # Pick the committed-by-this-transaction status back into the ORM object.
    db.refresh(order)


@router.get(
    "",
    response_model=ApiResponse[PaginatedData[OrderOut]],
    summary="订单分页列表（状态 / 日期 / 订单号筛选）",
    dependencies=[Depends(require_authenticated)],
)
def list_orders(
    q: str | None = Query(default=None, max_length=100),
    status: OrderStatus | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    sort_by: SortField = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    pagination: Pagination = Depends(pagination_params),
    db: Session = Depends(get_db),
):
    if q:
        q = q.strip()
        if not ORDER_NO_RE.fullmatch(q):
            raise ApiError(422, messages.ORDER_NO_INVALID)
    if start_date and end_date and start_date > end_date:
        raise ApiError(422, DATE_RANGE_ERROR)

    conditions = []
    if q:
        conditions.append(Order.order_no.ilike(f"%{q}%"))
    if status is not None:
        conditions.append(Order.status == status)
    if start_date is not None:
        conditions.append(Order.created_at >= day_bounds_utc(start_date)[0])
    if end_date is not None:
        conditions.append(Order.created_at < day_bounds_utc(end_date)[1])

    total = int(db.scalar(select(func.count()).select_from(Order).where(*conditions)) or 0)
    order_column = {
        "created_at": Order.created_at,
        "total_amount": Order.total_amount,
        "order_no": Order.order_no,
    }[sort_by]
    order_clause = order_column.asc() if sort_order == "asc" else order_column.desc()
    orders = db.scalars(
        _order_query()
        .where(*conditions)
        .order_by(order_clause, Order.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    items = [OrderOut.model_validate(order).model_dump() for order in orders]
    return success(page_data(items, total, pagination.page, pagination.page_size))


@router.get(
    "/{order_id}",
    response_model=ApiResponse[OrderOut],
    summary="订单详情",
    dependencies=[Depends(require_authenticated)],
)
def get_order(order_id: int, db: Session = Depends(get_db)):
    return success(OrderOut.model_validate(_get_order_or_404(db, order_id)).model_dump())


@router.post(
    "",
    response_model=ApiResponse[OrderOut],
    status_code=201,
    summary="创建订单（原子扣减库存，库存不足 409）",
)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_writer),
    _idempotency: str | None = Depends(idempotency_guard),
):
    if (
        payload.user_id is not None
        and payload.user_id != current_user.id
        and current_user.role != UserRole.ADMIN
    ):
        raise ApiError(403, messages.ORDER_USER_OVERRIDE_FORBIDDEN)

    customer_id = payload.user_id or current_user.id
    customer = db.get(User, customer_id)
    if customer is None:
        raise ApiError(404, messages.ORDER_CUSTOMER_NOT_FOUND)
    if customer.status == UserStatus.DISABLED:
        raise ApiError(403, messages.ORDER_CUSTOMER_DISABLED)

    products: dict[int, Product] = {}
    total_amount = 0
    for item in payload.items:
        product = db.get(Product, item.product_id)
        if product is None:
            raise ApiError(404, messages.PRODUCT_NOT_FOUND)
        if product.status != ProductStatus.ON_SALE:
            raise ApiError(409, f"{messages.PRODUCT_OFF_SALE}: {product.name}")
        if product.stock < item.quantity:
            raise ApiError(409, f"{messages.PRODUCT_STOCK_INSUFFICIENT}: {product.name}")
        products[item.product_id] = product
        total_amount += product.price * item.quantity

    # Atomic conditional update guarantees stock can never become negative even
    # when two requests race for the last unit.
    for item in payload.items:
        result = db.execute(
            update(Product)
            .where(Product.id == item.product_id, Product.stock >= item.quantity)
            .values(stock=Product.stock - item.quantity)
        )
        if result.rowcount != 1:
            product = products[item.product_id]
            raise ApiError(409, f"{messages.PRODUCT_STOCK_INSUFFICIENT}: {product.name}")

    now = utcnow()
    order_no = f"ORD{now:%Y%m%d%H%M%S}{uuid4().hex[:6].upper()}"
    order = Order(
        order_no=order_no,
        user_id=customer_id,
        total_amount=total_amount,
        status=OrderStatus.PENDING_PAID,
        created_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()
    for item in payload.items:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=products[item.product_id].price,
            )
        )
    db.commit()
    order = _get_order_or_404(db, order.id)
    return success(OrderOut.model_validate(order).model_dump(), messages.ORDER_CREATED)


@router.patch(
    "/{order_id}/status",
    response_model=ApiResponse[OrderOut],
    summary="订单状态流转（非法流转 422，并发冲突 409）",
)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_writer),
):
    order = _get_order_or_404(db, order_id)
    _ensure_can_manage(current_user, order)
    _apply_transition(db, order, payload.status)
    db.commit()
    order = _get_order_or_404(db, order.id)
    return success(OrderOut.model_validate(order).model_dump(), messages.ORDER_STATUS_UPDATED)


@router.post(
    "/{order_id}/refund",
    response_model=ApiResponse[OrderOut],
    summary="订单退款（仅 ADMIN，恢复库存）",
)
def refund_order(
    order_id: int,
    payload: OrderRefundRequest | None = None,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
):
    order = _get_order_or_404(db, order_id)
    if order.status == OrderStatus.REFUNDED:
        raise ApiError(409, messages.ORDER_ALREADY_REFUNDED)
    if OrderStatus.REFUNDED not in ALLOWED_TRANSITIONS[order.status]:
        raise ApiError(422, messages.ORDER_INVALID_TRANSITION)
    _apply_transition(db, order, OrderStatus.REFUNDED)
    order.refund_reason = payload.reason if payload is not None else None
    db.commit()
    order = _get_order_or_404(db, order.id)
    return success(OrderOut.model_validate(order).model_dump(), messages.ORDER_REFUNDED)
