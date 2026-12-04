from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import messages
from ..database import get_db
from ..errors import ApiError
from ..models import Category, Product
from ..responses import success
from ..schemas import (
    ApiResponse,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
)
from ..security import idempotency_guard, require_authenticated, require_writer

router = APIRouter(prefix="/categories", tags=["分类"])


def _build_tree(categories: list[Category]) -> list[CategoryOut]:
    nodes: dict[int, CategoryOut] = {
        category.id: CategoryOut(
            id=category.id,
            name=category.name,
            parent_id=category.parent_id,
            sort=category.sort,
            children=[],
        )
        for category in categories
    }
    roots: list[CategoryOut] = []
    for category in categories:
        node = nodes[category.id]
        if category.parent_id is not None and category.parent_id in nodes:
            nodes[category.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def _get_or_404(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise ApiError(404, messages.CATEGORY_NOT_FOUND)
    return category


def _validate_parent(db: Session, parent_id: int | None, current_id: int | None = None) -> None:
    if parent_id is None:
        return
    if current_id is not None and parent_id == current_id:
        raise ApiError(422, messages.CATEGORY_PARENT_INVALID)
    parent = db.get(Category, parent_id)
    if parent is None:
        raise ApiError(422, messages.CATEGORY_PARENT_INVALID)
    # Walk up to ensure the new parent is not one of our descendants.
    if current_id is not None:
        seen: set[int] = set()
        cursor: Category | None = parent
        while cursor is not None and cursor.id not in seen:
            if cursor.id == current_id:
                raise ApiError(422, messages.CATEGORY_PARENT_INVALID)
            seen.add(cursor.id)
            cursor = db.get(Category, cursor.parent_id) if cursor.parent_id else None


@router.get(
    "",
    response_model=ApiResponse[list[CategoryOut]],
    summary="分类树",
    dependencies=[Depends(require_authenticated)],
)
def list_categories(db: Session = Depends(get_db)):
    categories = db.scalars(select(Category).order_by(Category.sort.asc(), Category.id.asc())).all()
    return success([node.model_dump() for node in _build_tree(list(categories))])


@router.post(
    "",
    response_model=ApiResponse[CategoryOut],
    status_code=201,
    summary="新增分类",
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
    _idempotency: str | None = Depends(idempotency_guard),
):
    _validate_parent(db, payload.parent_id)
    category = Category(name=payload.name, parent_id=payload.parent_id, sort=payload.sort)
    db.add(category)
    db.commit()
    db.refresh(category)
    return success(CategoryOut.model_validate(category).model_dump(), messages.CATEGORY_CREATED)


@router.patch(
    "/{category_id}",
    response_model=ApiResponse[CategoryOut],
    summary="编辑分类",
)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    category = _get_or_404(db, category_id)
    data = payload.model_dump(exclude_unset=True)
    if "parent_id" in data:
        _validate_parent(db, data["parent_id"], current_id=category.id)
        category.parent_id = data["parent_id"]
    if "name" in data and data["name"] is not None:
        category.name = data["name"]
    if "sort" in data and data["sort"] is not None:
        category.sort = data["sort"]
    db.commit()
    db.refresh(category)
    return success(CategoryOut.model_validate(category).model_dump(), messages.CATEGORY_UPDATED)


@router.delete(
    "/{category_id}",
    response_model=ApiResponse[dict],
    summary="删除分类（有商品或子分类时 409）",
)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    _writer=Depends(require_writer),
):
    category = _get_or_404(db, category_id)
    if db.scalar(select(Product.id).where(Product.category_id == category.id).limit(1)):
        raise ApiError(409, messages.CATEGORY_HAS_PRODUCTS)
    if db.scalar(select(Category.id).where(Category.parent_id == category.id).limit(1)):
        raise ApiError(409, messages.CATEGORY_HAS_CHILDREN)
    db.delete(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, messages.CATEGORY_HAS_PRODUCTS) from exc
    return success({"id": category_id, "deleted": True}, messages.CATEGORY_DELETED)
