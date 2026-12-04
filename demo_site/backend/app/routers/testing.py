"""Test-only endpoints.

Mounted **only** when ``ENABLE_TEST_API=true`` *and* ``ENVIRONMENT=test``.
They exist so an e2e suite can restore a deterministic dataset without
restarting the server.  Nothing here is part of the product API contract.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from sqlalchemy import func, select

from .. import messages
from ..config import Settings, get_app_settings
from ..database import get_db
from ..errors import ApiError
from ..models import Category, Coupon, Order, Product, User
from ..responses import success
from ..schemas import ApiResponse
from ..seed import parse_seed_now, seed_database

router = APIRouter(prefix="/_test", tags=["测试专用"])


def _require_test_token(
    x_test_token: str | None = Header(default=None, alias="X-Test-Token"),
    settings: Settings = Depends(get_app_settings),
) -> Settings:
    if not settings.enable_test_api or settings.environment.lower() != "test":
        raise ApiError(404, messages.NOT_FOUND)
    if x_test_token != settings.test_token:
        raise ApiError(403, messages.TEST_TOKEN_INVALID)
    return settings


@router.post(
    "/reset",
    response_model=ApiResponse[dict],
    summary="重置到确定性种子数据（仅测试环境）",
)
def reset_data(
    settings: Settings = Depends(_require_test_token),
    db=Depends(get_db),
):
    summary = seed_database(
        db,
        settings.upload_dir,
        now=parse_seed_now(settings.seed_now),
        force=True,
    )
    return success(summary, messages.TEST_RESET_DONE)


@router.get(
    "/state",
    response_model=ApiResponse[dict],
    summary="当前数据量（仅测试环境，用于断言前置条件）",
)
def data_state(
    _settings: Settings = Depends(_require_test_token),
    db=Depends(get_db),
):
    def count(model) -> int:
        return int(db.scalar(select(func.count()).select_from(model)) or 0)

    return success(
        {
            "users": count(User),
            "categories": count(Category),
            "products": count(Product),
            "orders": count(Order),
            "coupons": count(Coupon),
        },
        messages.OK,
    )
