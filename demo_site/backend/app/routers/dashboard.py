from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import messages
from ..config import Settings, get_app_settings
from ..database import get_db
from ..models import Order, OrderStatus, Product, ProductStatus
from ..responses import success
from ..schemas import ApiResponse, DashboardSummary, ProductOut
from ..security import require_authenticated
from ..timeutils import today_bounds_utc, utcnow

router = APIRouter(prefix="/dashboard", tags=["数据看板"])


@router.get(
    "/summary",
    response_model=ApiResponse[DashboardSummary],
    summary="看板汇总（今日订单 / GMV / 商品数 / 低库存）",
    dependencies=[Depends(require_authenticated)],
)
def dashboard_summary(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
):
    # "Today" is always the UTC+8 natural day, matching the order date filter.
    start_utc, end_utc = today_bounds_utc()
    low_stock_threshold = settings.low_stock_threshold

    today_order_count = int(
        db.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.created_at >= start_utc, Order.created_at < end_utc)
        )
        or 0
    )
    today_gmv = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                Order.created_at >= start_utc,
                Order.created_at < end_utc,
                Order.status != OrderStatus.REFUNDED,
            )
        )
        or 0
    )
    total_products = int(db.scalar(select(func.count()).select_from(Product)) or 0)
    low_stock_count = int(
        db.scalar(
            select(func.count())
            .select_from(Product)
            .where(
                Product.status == ProductStatus.ON_SALE,
                Product.stock <= low_stock_threshold,
            )
        )
        or 0
    )
    low_stock_products = db.scalars(
        select(Product)
        .options(selectinload(Product.category))
        .where(
            Product.status == ProductStatus.ON_SALE,
            Product.stock <= low_stock_threshold,
        )
        .order_by(Product.stock.asc(), Product.id.asc())
        .limit(10)
    ).all()

    data = DashboardSummary(
        today_order_count=today_order_count,
        today_gmv=today_gmv,
        total_products=total_products,
        low_stock_count=low_stock_count,
        low_stock_threshold=low_stock_threshold,
        low_stock_products=[ProductOut.model_validate(product) for product in low_stock_products],
        generated_at=utcnow(),
    )
    return success(data.model_dump(), messages.DASHBOARD_LOADED)
