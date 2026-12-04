"""Regression tests for the contract / permission fixes.

Each test maps to a finding from ``docs/testability-audit.md``.
"""

from __future__ import annotations

import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Order, OrderStatus

from .conftest import auth_headers, login


def headers_for(ctx, email="admin@test.com", password="Admin12345"):
    return auth_headers(login(ctx.client, email, password)["access_token"])


# ---------------------------------------------------------------------------
# P0-1  time contract
# ---------------------------------------------------------------------------
def test_every_datetime_is_timezone_aware(ctx):
    headers = headers_for(ctx)
    payloads = [
        ctx.client.get("/api/v1/products?page_size=1", headers=headers).json()["data"]["items"][0],
        ctx.client.get("/api/v1/users?page_size=1", headers=headers).json()["data"]["items"][0],
        ctx.client.get("/api/v1/orders?page_size=1", headers=headers).json()["data"]["items"][0],
        ctx.client.get("/api/v1/coupons?page_size=1", headers=headers).json()["data"]["items"][0],
        ctx.client.get("/api/v1/dashboard/summary", headers=headers).json()["data"],
    ]
    for payload in payloads:
        for key in ("created_at", "expire_at", "generated_at"):
            value = payload.get(key)
            if value is None:
                continue
            assert value.endswith("+00:00"), f"{key} must carry a UTC offset, got {value}"
            parsed = datetime.fromisoformat(value)
            assert parsed.utcoffset() is not None


def test_order_date_filter_uses_app_timezone(ctx):
    """An order at 2026-01-02 00:30 (UTC+8) belongs to Jan 2, not Jan 1."""
    headers = headers_for(ctx)
    with ctx.app.state.session_factory() as db:
        db.add(
            Order(
                order_no="TZBOUND001",
                user_id=ctx.user_ids["viewer"],
                total_amount=100,
                status=OrderStatus.PAID,
                created_at=datetime(2026, 1, 1, 16, 30),  # UTC == 2026-01-02 00:30 +08
                updated_at=datetime(2026, 1, 1, 16, 30),
            )
        )
        db.commit()

    def total(day: str) -> int:
        response = ctx.client.get(
            f"/api/v1/orders?start_date={day}&end_date={day}", headers=headers
        )
        assert response.status_code == 200
        return response.json()["data"]["total"]

    assert total("2026-01-02") == 1
    assert total("2026-01-01") == 0


# ---------------------------------------------------------------------------
# P1-3  uniform 422 body
# ---------------------------------------------------------------------------
def test_business_422_also_carries_errors_array(ctx):
    headers = headers_for(ctx)
    business = ctx.client.get(
        "/api/v1/orders?start_date=2026-12-31&end_date=2026-01-01", headers=headers
    )
    assert business.status_code == 422
    assert business.json()["message"] == "开始日期不能晚于结束日期"
    errors = business.json()["data"]["errors"]
    assert errors and errors[0] == {
        "loc": "business",
        "msg": "开始日期不能晚于结束日期",
        "type": "business_rule",
    }

    schema = ctx.client.post(
        "/api/v1/products",
        json={"name": "x", "sku": "ab", "category_id": 1, "price": 0, "stock": 0},
        headers=headers,
    )
    assert schema.status_code == 422
    assert schema.json()["data"]["errors"]
    assert schema.json()["data"]["errors"][0]["loc"].startswith("body")


# ---------------------------------------------------------------------------
# P1-4  error code semantics
# ---------------------------------------------------------------------------
def test_missing_category_is_404(ctx):
    headers = headers_for(ctx)
    response = ctx.client.post(
        "/api/v1/products",
        json={
            "name": "分类不存在商品",
            "sku": "NOCAT-001",
            "category_id": 999999,
            "price": 100,
            "stock": 1,
        },
        headers={**headers, "Idempotency-Key": "no-category-key-001"},
    )
    assert response.status_code == 404
    assert response.json()["message"] == "商品分类不存在"


def test_order_customer_not_found_and_disabled(ctx):
    headers = headers_for(ctx)
    missing = ctx.client.post(
        "/api/v1/orders",
        json={"user_id": 999999, "items": [{"product_id": ctx.product_ids["unused"], "quantity": 1}]},
        headers={**headers, "Idempotency-Key": "cust-missing-key-01"},
    )
    assert missing.status_code == 404
    assert missing.json()["message"] == "下单用户不存在"

    disabled_id = with_disabled_user(ctx)
    disabled = ctx.client.post(
        "/api/v1/orders",
        json={"user_id": disabled_id, "items": [{"product_id": ctx.product_ids["unused"], "quantity": 1}]},
        headers={**headers, "Idempotency-Key": "cust-disabled-key-1"},
    )
    assert disabled.status_code == 403
    assert disabled.json()["message"] == "下单用户已被禁用"


def with_disabled_user(ctx) -> int:
    from app.models import User, UserRole, UserStatus
    from app.security import hash_password

    with ctx.app.state.session_factory() as db:
        user = User(
            email="disabled-customer@test.com",
            password_hash=hash_password("Disabled123"),
            nickname="禁用买家",
            role=UserRole.VIEWER,
            status=UserStatus.DISABLED,
        )
        db.add(user)
        db.commit()
        return user.id


# ---------------------------------------------------------------------------
# P1-1  idempotency scope
# ---------------------------------------------------------------------------
def test_idempotency_key_is_scoped_per_endpoint(ctx):
    headers = headers_for(ctx)
    key = {"Idempotency-Key": "shared-key-across-endpoints"}

    category = ctx.client.post(
        "/api/v1/categories", json={"name": "幂等分类", "sort": 1}, headers={**headers, **key}
    )
    assert category.status_code == 201

    product = ctx.client.post(
        "/api/v1/products",
        json={
            "name": "幂等商品",
            "sku": "IDEM-SCOPE-01",
            "category_id": ctx.category_ids["phone"],
            "price": 100,
            "stock": 1,
        },
        headers={**headers, **key},
    )
    assert product.status_code == 201

    replay = ctx.client.post(
        "/api/v1/categories", json={"name": "幂等分类2", "sort": 2}, headers={**headers, **key}
    )
    assert replay.status_code == 409
    assert replay.json()["message"] == "请勿重复提交"


# ---------------------------------------------------------------------------
# P1-5  concurrent refund must restore stock exactly once
# ---------------------------------------------------------------------------
def test_concurrent_refund_restores_stock_once(ctx):
    admin = headers_for(ctx)
    operator = headers_for(ctx, "operator@test.com", "Operator12345")
    order_id = ctx.order_ids[0]  # seeded as PAID, contains 1 x phone
    product_id = ctx.product_ids["phone"]

    before = ctx.client.get(f"/api/v1/products/{product_id}", headers=admin).json()["data"]["stock"]

    def refund(i: int) -> int:
        with TestClient(ctx.app) as client:
            return client.post(
                f"/api/v1/orders/{order_id}/refund", json={"reason": f"race-{i}"}, headers=admin
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(pool.map(refund, [1, 2]))

    assert statuses == [200, 409], statuses
    after = ctx.client.get(f"/api/v1/products/{product_id}", headers=admin).json()["data"]["stock"]
    assert after == before + 1

    # refund is admin-only now
    assert (
        ctx.client.post(
            f"/api/v1/orders/{ctx.order_ids[1]}/refund", json={}, headers=operator
        ).status_code
        == 403
    )


def test_refund_reason_is_persisted(ctx):
    admin = headers_for(ctx)
    response = ctx.client.post(
        f"/api/v1/orders/{ctx.order_ids[0]}/refund",
        json={"reason": "用户申请退款"},
        headers=admin,
    )
    assert response.status_code == 200
    assert response.json()["data"]["refund_reason"] == "用户申请退款"


# ---------------------------------------------------------------------------
# P1-11  permission granularity
# ---------------------------------------------------------------------------
def test_operator_cannot_impersonate_but_can_order_for_self(ctx):
    operator = headers_for(ctx, "operator@test.com", "Operator12345")
    product = ctx.product_ids["unused"]

    impersonate = ctx.client.post(
        "/api/v1/orders",
        json={"user_id": ctx.user_ids["admin"], "items": [{"product_id": product, "quantity": 1}]},
        headers={**operator, "Idempotency-Key": "impersonate-key-01"},
    )
    assert impersonate.status_code == 403
    assert impersonate.json()["message"] == "只有管理员可以替其他用户下单"

    own = ctx.client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": product, "quantity": 1}]},
        headers={**operator, "Idempotency-Key": "own-order-key-0001"},
    )
    assert own.status_code == 201
    assert own.json()["data"]["user_id"] == ctx.user_ids["operator"]

    explicit_self = ctx.client.post(
        "/api/v1/orders",
        json={
            "user_id": ctx.user_ids["operator"],
            "items": [{"product_id": product, "quantity": 1}],
        },
        headers={**operator, "Idempotency-Key": "own-order-key-0002"},
    )
    assert explicit_self.status_code == 201


# ---------------------------------------------------------------------------
# P1-6  password reset revokes sessions
# ---------------------------------------------------------------------------
def test_password_reset_revokes_existing_tokens(ctx):
    admin = headers_for(ctx)
    operator_login = login(ctx.client, "operator@test.com", "Operator12345")
    operator = auth_headers(operator_login["access_token"])
    assert ctx.client.get("/api/v1/auth/me", headers=operator).status_code == 200

    reset = ctx.client.post(
        f"/api/v1/users/{ctx.user_ids['operator']}/reset-password",
        json={"new_password": "BrandNew123"},
        headers=admin,
    )
    assert reset.status_code == 200

    revoked = ctx.client.get("/api/v1/auth/me", headers=operator)
    assert revoked.status_code == 401
    assert revoked.json()["message"] == "登录状态已失效，请重新登录"

    # The refresh token issued before the reset is rejected too.
    refresh = ctx.client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": operator_login["refresh_token"]},
    )
    assert refresh.status_code == 401

    fresh = login(ctx.client, "operator@test.com", "BrandNew123")
    assert fresh["user"]["id"] == ctx.user_ids["operator"]


# ---------------------------------------------------------------------------
# Contract polish
# ---------------------------------------------------------------------------
def test_logout_without_body_is_accepted(ctx):
    admin = headers_for(ctx)
    response = ctx.client.post("/api/v1/auth/logout", headers=admin)
    assert response.status_code == 200
    assert response.json()["message"] == "已退出登录"
    assert ctx.client.get("/api/v1/auth/me", headers=admin).status_code == 401


def test_request_id_is_exposed(ctx):
    response = ctx.client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers.get("X-Request-Id")

    echoed = ctx.client.get("/api/v1/health", headers={"X-Request-Id": "trace-me-123"})
    assert echoed.headers["X-Request-Id"] == "trace-me-123"


def test_sort_by_supported_for_orders_and_coupons(ctx):
    headers = headers_for(ctx)
    orders = ctx.client.get(
        "/api/v1/orders?sort_by=total_amount&sort_order=asc&page_size=10", headers=headers
    )
    assert orders.status_code == 200
    amounts = [item["total_amount"] for item in orders.json()["data"]["items"]]
    assert amounts == sorted(amounts)

    coupons = ctx.client.get(
        "/api/v1/coupons?sort_by=value&sort_order=desc&page_size=10", headers=headers
    )
    assert coupons.status_code == 200
    values = [item["value"] for item in coupons.json()["data"]["items"]]
    assert values == sorted(values, reverse=True)

    bad = ctx.client.get("/api/v1/orders?sort_by=nope", headers=headers)
    assert bad.status_code == 422


def test_same_status_transition_is_a_clear_conflict(ctx):
    headers = headers_for(ctx)
    response = ctx.client.patch(
        f"/api/v1/orders/{ctx.order_ids[0]}/status",
        json={"status": "PAID"},
        headers=headers,
    )
    assert response.status_code == 409
    assert response.json()["message"] == "订单已处于该状态"


# ---------------------------------------------------------------------------
# P0-2  deterministic reset surface
# ---------------------------------------------------------------------------
def _test_app(**overrides) -> TestClient:
    tmp = tempfile.mkdtemp()
    settings = Settings(
        database_url=f"sqlite:///{tmp}/reset.sqlite3",
        upload_dir=f"{tmp}/uploads",
        secret_key="test-secret-key-for-pytest-0123456789",
        auto_seed=False,
        **overrides,
    )
    return TestClient(create_app(settings=settings), raise_server_exceptions=False)


def test_test_api_is_not_mounted_by_default(ctx):
    response = ctx.client.post(
        "/api/v1/_test/reset", headers={"X-Test-Token": "local-test-token"}
    )
    assert response.status_code == 404


def test_test_api_reset_is_deterministic():
    client = _test_app(
        environment="test",
        enable_test_api=True,
        test_token="e2e-token",
        seed_now="2026-01-01T00:00:00Z",
    )
    with client:
        unauthorized = client.post("/api/v1/_test/reset")
        assert unauthorized.status_code == 403
        assert unauthorized.json()["message"] == "测试令牌无效"

        first = client.post("/api/v1/_test/reset", headers={"X-Test-Token": "e2e-token"})
        assert first.status_code == 200
        assert first.json()["data"]["users"] == 4

        state = client.get("/api/v1/_test/state", headers={"X-Test-Token": "e2e-token"})
        counts = state.json()["data"]
        assert counts == {
            "users": 4,
            "categories": 3,
            "products": 10,
            "orders": 5,
            "coupons": 2,
        }

        admin = auth_headers(
            login(client, "admin@test.com", "Admin@123")["access_token"]
        )
        first_order = client.get("/api/v1/orders?sort_order=asc", headers=admin).json()["data"][
            "items"
        ][0]

        again = client.post("/api/v1/_test/reset", headers={"X-Test-Token": "e2e-token"})
        assert again.status_code == 200
        second_order = client.get("/api/v1/orders?sort_order=asc", headers=admin).json()["data"][
            "items"
        ][0]

        assert first_order["id"] == second_order["id"]
        assert first_order["order_no"] == second_order["order_no"]
        assert first_order["created_at"] == second_order["created_at"]
        assert first_order["created_at"].endswith("+00:00")


def test_seed_clock_is_pinned_and_low_stock_threshold_is_configurable():
    client = _test_app(
        environment="test",
        enable_test_api=True,
        test_token="e2e-token",
        seed_now="2026-06-01T12:00:00+08:00",
        low_stock_threshold=5,
    )
    with client:
        client.post("/api/v1/_test/reset", headers={"X-Test-Token": "e2e-token"})
        admin = auth_headers(login(client, "admin@test.com", "Admin@123")["access_token"])
        summary = client.get("/api/v1/dashboard/summary", headers=admin).json()["data"]
        assert summary["low_stock_threshold"] == 5
        # generated_at is "now", not the seed clock
        assert summary["generated_at"].endswith("+00:00")
