from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import messages
from .config import Settings, get_settings
from .database import Base, make_engine, make_session_factory
from .errors import ApiError
from .migrations import migrate_schema
from .routers import auth, categories, coupons, dashboard, orders, products, uploads, users

logger = logging.getLogger("ecommerce_admin")

TAGS_METADATA = [
    {"name": "认证", "description": "注册、登录、刷新令牌、登出"},
    {"name": "用户管理", "description": "仅 ADMIN 可访问"},
    {"name": "分类", "description": "分类树与分类维护"},
    {"name": "商品", "description": "商品 CRUD、上下架、图片"},
    {"name": "订单", "description": "订单查询、状态流转、退款"},
    {"name": "优惠券", "description": "优惠券 CRUD 与启停"},
    {"name": "数据看板", "description": "今日订单、GMV、库存预警"},
    {"name": "文件上传", "description": "本地图片上传"},
]


def _error_response(status_code: int, message: str, data: Any = None) -> JSONResponse:
    # 422 always carries a machine-readable ``data.errors`` list so clients do
    # not have to branch on "business rule" vs "schema validation".
    if status_code == 422 and data is None:
        data = {"errors": [{"loc": "business", "msg": message, "type": "business_rule"}]}
    return JSONResponse(
        status_code=status_code,
        content={"code": status_code, "message": message, "data": data},
    )


FIXED_ACCOUNTS_HINT = (
    "当前数据库不是固定测试数据集（缺少 admin@test.com / operator@test.com / "
    "viewer@test.com / disabled@test.com）。seed 是幂等的，不会覆盖已有用户；"
    "请执行 `python scripts/reset_and_seed.py` 重建。"
)


def dataset_status(session_factory) -> str:
    """Classify the database so a stale dev DB cannot silently look healthy.

    - ``fixed``: all four fixed test accounts exist
    - ``legacy``: users exist but the fixed accounts are missing
    - ``empty``: no users at all
    """
    from .models import User
    from .seed import TEST_ACCOUNTS

    expected = {account[0] for account in TEST_ACCOUNTS}
    with session_factory() as db:
        emails = set(db.scalars(select(User.email)).all())
    if not emails:
        return "empty"
    return "fixed" if expected.issubset(emails) else "legacy"


def create_app(
    database_url: str | None = None,
    *,
    seed_data: bool | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Application factory, usable directly with ``fastapi.testclient.TestClient``."""
    app_settings = settings or get_settings()
    if database_url is not None:
        app_settings = app_settings.model_copy(update={"database_url": database_url})

    engine = make_engine(app_settings.database_url)
    session_factory = make_session_factory(engine)
    Base.metadata.create_all(engine)
    migrate_schema(engine)
    Path(app_settings.upload_dir).mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title=app_settings.app_name,
        version="1.1.0",
        description=(
            "电商运营管理后台 API。统一响应结构 "
            '`{"code": 0, "message": "ok", "data": ...}`；'
            "分页数据为 `items/total/page/page_size`；"
            "所有时间字段均为带时区偏移的 ISO-8601。"
        ),
        openapi_tags=TAGS_METADATA,
        docs_url="/docs" if app_settings.docs_enabled else None,
        redoc_url="/redoc" if app_settings.docs_enabled else None,
        openapi_url="/openapi.json" if app_settings.docs_enabled else None,
    )
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    @app.middleware("http")
    async def _request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response

    for router in (
        auth.router,
        users.router,
        categories.router,
        products.router,
        orders.router,
        coupons.router,
        dashboard.router,
        uploads.router,
    ):
        app.include_router(router, prefix=app_settings.api_prefix)

    # Test-only surface, never mounted unless explicitly enabled.
    if app_settings.enable_test_api and app_settings.environment.lower() == "test":
        from .routers import testing

        app.include_router(testing.router, prefix=app_settings.api_prefix)

    @app.get(f"{app_settings.api_prefix}/health", tags=["系统"], summary="健康检查")
    def health(request: Request):
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "status": "ok",
                "version": "1.1.0",
                "dataset": dataset_status(request.app.state.session_factory),
            },
        }

    @app.get("/", include_in_schema=False)
    def root():
        return {
            "code": 0,
            "message": "ok",
            "data": {"name": app_settings.app_name, "docs": "/docs", "api": app_settings.api_prefix},
        }

    @app.exception_handler(ApiError)
    async def _api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(exc.status_code, exc.message, exc.data)

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": ".".join(str(part) for part in error.get("loc", [])),
                "msg": str(error.get("msg", messages.VALIDATION_ERROR)),
                "type": str(error.get("type", "value_error")),
            }
            for error in exc.errors()
        ]
        return _error_response(422, messages.VALIDATION_ERROR, {"errors": errors})

    @app.exception_handler(StarletteHTTPException)
    async def _http_error_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == 404:
            message = messages.NOT_FOUND
        elif exc.status_code == 405:
            message = messages.METHOD_NOT_ALLOWED
        elif exc.status_code == 401:
            message = messages.AUTH_UNAUTHORIZED
        elif exc.status_code == 403:
            message = messages.AUTH_FORBIDDEN
        else:
            message = str(exc.detail)
        return _error_response(exc.status_code, message)

    @app.exception_handler(IntegrityError)
    async def _integrity_error_handler(_request: Request, _exc: IntegrityError) -> JSONResponse:
        return _error_response(409, messages.DATABASE_CONFLICT)

    @app.exception_handler(Exception)
    async def _unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server error [request_id=%s]: %s",
            getattr(request.state, "request_id", "-"),
            exc,
        )
        return _error_response(500, messages.INTERNAL_ERROR)

    upload_dir = Path(app_settings.upload_dir)
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")

    if seed_data is None:
        seed_data = app_settings.auto_seed
    if seed_data:
        from .seed import parse_seed_now, seed_database

        with session_factory() as db:
            seed_database(
                db,
                app_settings.upload_dir,
                now=parse_seed_now(app_settings.seed_now),
            )

    status = dataset_status(session_factory)
    app.state.dataset_status = status
    if status == "legacy":
        logger.warning(FIXED_ACCOUNTS_HINT)

    return app


app = create_app()
