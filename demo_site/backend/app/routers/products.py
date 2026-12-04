from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import messages
from ..database import get_db
from ..errors import ApiError
from ..models import Category, OrderItem, Product, ProductStatus
from ..responses import Pagination, page_data, pagination_params, success
from ..schemas import (
    ApiResponse,
    PaginatedData,
    ProductCreate,
    ProductOut,
    ProductStatusUpdate,
    ProductUpdate,
)
from ..security import idempotency_guard, require_authenticated, require_writer
from ..validation import ensure_safe_search

router = APIRouter(prefix="/products", tags=["商品"])

SortField = Literal["created_at", "price", "stock", "name"]


def _get_or_404(db: Session, product_id: int) -> Product:
    product = db.scalar(
        select(Product).options(selectinload(Product.category)).where(Product.id == product_id)
    )
    if product is None:
        raise ApiError(404, messages.PRODUCT_NOT_FOUND)
    return product


def _ensure_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise ApiError(404, messages.PRODUCT_CATEGORY_NOT_FOUND)
    return category


@router.get(
    "",
    response_model=ApiResponse[PaginatedData[ProductOut]],
    summary="商品分页列表",
    dependencies=[Depends(require_authenticated)],
)
def list_products(
    q: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, gt=0),
    status: ProductStatus | None = None,
    sort_by: SortField = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    pagination: Pagination = Depends(pagination_params),
    db: Session = Depends(get_db),
):
    q = ensure_safe_search(q, "商品搜索关键词")
    conditions = []
    if q:
        like = f"%{q}%"
        conditions.append(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    if category_id is not None:
        conditions.append(Product.category_id == category_id)
    if status is not None:
        conditions.append(Product.status == status)

    total = int(db.scalar(select(func.count()).select_from(Product).where(*conditions)) or 0)
    order_column = {
        "created_at": Product.created_at,
        "price": Product.price,
        "stock": Product.stock,
        "name": Product.name,
    }[sort_by]
    order_clause = order_column.asc() if sort_order == "asc" else order_column.desc()
    products = db.scalars(
        select(Product)
        .options(selectinload(Product.category))
        .where(*conditions)
        .order_by(order_clause, Product.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return success(
        page_data(
            [ProductOut.model_validate(product).model_dump() for product in products],
            total,
            pagination.page,
            pagination.page_size,
        )
    )


@router.get(
    "/{product_id}",
    response_model=ApiResponse[ProductOut],
    summary="商品详情",
    dependencies=[Depends(require_authenticated)],
)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return success(ProductOut.model_validate(_get_or_404(db, product_id)).model_dump())


@router.post(
    "",
    response_model=ApiResponse[ProductOut],
    status_code=201,
    summary="新增商品",
)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
    _idempotency: str | None = Depends(idempotency_guard),
):
    _ensure_category(db, payload.category_id)
    if db.scalar(select(Product.id).where(Product.sku == payload.sku)) is not None:
        raise ApiError(409, messages.PRODUCT_SKU_EXISTS)
    product = Product(
        name=payload.name,
        sku=payload.sku,
        category_id=payload.category_id,
        price=payload.price,
        stock=payload.stock,
        status=payload.status,
        image_url=payload.image_url,
        description=payload.description,
    )
    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.PRODUCT_SKU_EXISTS) from exc
    product = _get_or_404(db, product.id)
    return success(ProductOut.model_validate(product).model_dump(), messages.PRODUCT_CREATED)


@router.patch(
    "/{product_id}",
    response_model=ApiResponse[ProductOut],
    summary="编辑商品",
)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    product = _get_or_404(db, product_id)
    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data and data["category_id"] is not None:
        _ensure_category(db, data["category_id"])
        product.category_id = data["category_id"]
    if "sku" in data and data["sku"] is not None and data["sku"] != product.sku:
        duplicate = db.scalar(
            select(Product.id).where(Product.sku == data["sku"], Product.id != product.id)
        )
        if duplicate is not None:
            raise ApiError(409, messages.PRODUCT_SKU_EXISTS)
        product.sku = data["sku"]
    for field in ("name", "price", "stock", "status"):
        if field in data and data[field] is not None:
            setattr(product, field, data[field])
    for field in ("image_url", "description"):
        if field in data:
            setattr(product, field, data[field])
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.PRODUCT_SKU_EXISTS) from exc
    product = _get_or_404(db, product.id)
    return success(ProductOut.model_validate(product).model_dump(), messages.PRODUCT_UPDATED)


@router.patch(
    "/{product_id}/status",
    response_model=ApiResponse[ProductOut],
    summary="上下架商品",
)
def update_product_status(
    product_id: int,
    payload: ProductStatusUpdate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    product = _get_or_404(db, product_id)
    product.status = payload.status
    db.commit()
    product = _get_or_404(db, product.id)
    return success(
        ProductOut.model_validate(product).model_dump(), messages.PRODUCT_STATUS_UPDATED
    )


@router.delete(
    "/{product_id}",
    response_model=ApiResponse[dict],
    summary="删除商品（被订单引用时 409）",
)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    product = _get_or_404(db, product_id)
    referenced = db.scalar(
        select(OrderItem.id).where(OrderItem.product_id == product.id).limit(1)
    )
    if referenced is not None:
        raise ApiError(409, messages.PRODUCT_REFERENCED)
    db.delete(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.PRODUCT_REFERENCED) from exc
    return success({"id": product_id, "deleted": True}, messages.PRODUCT_DELETED)
