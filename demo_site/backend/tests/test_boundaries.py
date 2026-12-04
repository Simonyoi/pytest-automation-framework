"""Boundary and exception-handling matrix (turn 4).

Every test maps to one numbered rule from ``docs/edge-cases.md`` and asserts an
explicit status code plus a response-body field, so nothing can fail silently.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.models import Coupon, CouponType, Product

from .conftest import auth_headers, login

APP_TZ = timezone(timedelta(hours=8))


def headers_for(ctx, email="admin@test.com", password="Admin12345"):
    return auth_headers(login(ctx.client, email, password)["access_token"])


def error_locs(response) -> set[str]:
    return {item["loc"] for item in response.json()["data"]["errors"]}


def to_utc_naive(local: datetime) -> datetime:
    return local.astimezone(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# 1. Email / password validation -> 422 with field-level errors
# ---------------------------------------------------------------------------
def test_email_and_password_validation_is_field_level(ctx):
    bad_email = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "GoodPass1", "nickname": "用户"},
    )
    assert bad_email.status_code == 422
    assert "body.email" in error_locs(bad_email)
    assert bad_email.json()["data"]["errors"][0]["type"]

    short = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "short@test.com", "password": "Ab1", "nickname": "用户"},
    )
    assert short.status_code == 422
    assert "body.password" in error_locs(short)
    assert "至少 8 位" in short.json()["data"]["errors"][0]["msg"]

    no_digit = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "nodigit@test.com", "password": "abcdefgh", "nickname": "用户"},
    )
    assert no_digit.status_code == 422
    assert "数字" in no_digit.json()["data"]["errors"][0]["msg"]

    no_letter = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "noletter@test.com", "password": "12345678", "nickname": "用户"},
    )
    assert no_letter.status_code == 422
    assert "字母" in no_letter.json()["data"]["errors"][0]["msg"]


# ---------------------------------------------------------------------------
# 2. Overlong / special characters / SQL injection -> 422
# ---------------------------------------------------------------------------
def test_overlong_and_dangerous_text_is_rejected(ctx):
    headers = headers_for(ctx)

    long_name = ctx.client.post(
        "/api/v1/products",
        json={
            "name": "长" * 300,
            "sku": "LONG-001",
            "category_id": ctx.category_ids["phone"],
            "price": 100,
            "stock": 1,
        },
        headers={**headers, "Idempotency-Key": "long-name-key-01"},
    )
    assert long_name.status_code == 422
    assert "body.name" in error_locs(long_name)

    long_url = ctx.client.patch(
        f"/api/v1/products/{ctx.product_ids['unused']}",
        json={"image_url": "/uploads/" + "a" * 300 + ".png"},
        headers=headers,
    )
    assert long_url.status_code == 422
    assert "body.image_url" in error_locs(long_url)

    special = ctx.client.post(
        "/api/v1/products",
        json={
            "name": "坏<script>名称",
            "sku": "SPEC-001",
            "category_id": ctx.category_ids["phone"],
            "price": 100,
            "stock": 1,
        },
        headers={**headers, "Idempotency-Key": "special-name-key-1"},
    )
    assert special.status_code == 422
    assert "非法特殊字符" in special.json()["data"]["errors"][0]["msg"]

    sqli = ctx.client.post(
        "/api/v1/products",
        json={
            "name": "x' OR 1=1 --",
            "sku": "SQLI-001",
            "category_id": ctx.category_ids["phone"],
            "price": 100,
            "stock": 1,
        },
        headers={**headers, "Idempotency-Key": "sqli-name-key-0001"},
    )
    assert sqli.status_code == 422
    assert "body.name" in error_locs(sqli)


# ---------------------------------------------------------------------------
# 3. Price / stock boundaries -> 422
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "payload_patch, field",
    [
        ({"price": 0}, "body.price"),
        ({"price": -1}, "body.price"),
        ({"stock": -1}, "body.stock"),
        ({"stock": 1.5}, "body.stock"),
    ],
)
def test_price_and_stock_boundaries(ctx, payload_patch, field):
    headers = headers_for(ctx)
    response = ctx.client.patch(
        f"/api/v1/products/{ctx.product_ids['unused']}", json=payload_patch, headers=headers
    )
    assert response.status_code == 422
    assert field in error_locs(response)


# ---------------------------------------------------------------------------
# 4. Reverse date range -> 422
# ---------------------------------------------------------------------------
def test_reverse_date_range_is_rejected(ctx):
    headers = headers_for(ctx)
    response = ctx.client.get(
        "/api/v1/orders?start_date=2026-12-31&end_date=2026-01-01", headers=headers
    )
    assert response.status_code == 422
    assert response.json()["message"] == "开始日期不能晚于结束日期"
    assert response.json()["data"]["errors"][0]["type"] == "business_rule"


# ---------------------------------------------------------------------------
# 5. Duplicate submit -> 409 (backend idempotency)
# ---------------------------------------------------------------------------
def test_duplicate_submit_with_same_idempotency_key_is_409(ctx):
    headers = headers_for(ctx)
    body = {
        "code": "IDEMP10",
        "type": "FULL_REDUCTION",
        "threshold": 10000,
        "value": 1000,
        "expire_at": "2027-12-31T00:00:00+00:00",
        "enabled": True,
    }
    key = {"Idempotency-Key": "dup-submit-key-0001"}

    first = ctx.client.post("/api/v1/coupons", json=body, headers={**headers, **key})
    assert first.status_code == 201

    replay = ctx.client.post("/api/v1/coupons", json=body, headers={**headers, **key})
    assert replay.status_code == 409
    assert replay.json()["message"] == "请勿重复提交"


# ---------------------------------------------------------------------------
# 6. Pagination overflow -> empty items, correct total
# ---------------------------------------------------------------------------
def test_pagination_overflow_returns_empty_items(ctx):
    headers = headers_for(ctx)
    response = ctx.client.get("/api/v1/orders?page=999&page_size=10", headers=headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["items"] == []
    assert data["total"] == 2
    assert data["page"] == 999


# ---------------------------------------------------------------------------
# 7. Delete a product referenced by an order -> 409 with reason
# ---------------------------------------------------------------------------
def test_delete_referenced_product_reports_reason(ctx):
    headers = headers_for(ctx)
    response = ctx.client.delete(
        f"/api/v1/products/{ctx.product_ids['phone']}", headers=headers
    )
    assert response.status_code == 409
    assert response.json()["message"] == "该商品已被订单引用，无法删除"


# ---------------------------------------------------------------------------
# 8. Illegal order transition -> 422
# ---------------------------------------------------------------------------
def test_illegal_order_transition_is_422(ctx):
    headers = headers_for(ctx)
    completed_id = ctx.order_ids[1]  # seeded as COMPLETED
    response = ctx.client.patch(
        f"/api/v1/orders/{completed_id}/status",
        json={"status": "PENDING_PAID"},
        headers=headers,
    )
    assert response.status_code == 422
    assert "COMPLETED -> PENDING_PAID" in response.json()["message"]

    same = ctx.client.patch(
        f"/api/v1/orders/{completed_id}/status",
        json={"status": "COMPLETED"},
        headers=headers,
    )
    assert same.status_code == 409
    assert same.json()["message"] == "订单已处于该状态"


# ---------------------------------------------------------------------------
# 9. Duplicate coupon code -> 409
# ---------------------------------------------------------------------------
def test_duplicate_coupon_code_is_409(ctx):
    headers = headers_for(ctx)
    response = ctx.client.post(
        "/api/v1/coupons",
        json={
            "code": "SAVE10",
            "type": "FULL_REDUCTION",
            "threshold": 10000,
            "value": 1000,
            "expire_at": "2027-12-31T00:00:00+00:00",
            "enabled": True,
        },
        headers={**headers, "Idempotency-Key": "dup-coupon-key-0001"},
    )
    assert response.status_code == 409
    assert response.json()["message"] == "优惠券编码已存在"


# ---------------------------------------------------------------------------
# 10. Coupon expiry boundary: usable through the whole expiry day (UTC+8)
# ---------------------------------------------------------------------------
def test_coupon_expiry_rule_is_end_of_day_utc8(ctx):
    headers = headers_for(ctx)
    now_local = datetime.now(APP_TZ)

    specs = {
        "TODAY": now_local.replace(hour=23, minute=59, second=59, microsecond=0),
        "YESTERDAY": (now_local - timedelta(days=1)).replace(
            hour=23, minute=59, second=59, microsecond=0
        ),
        "TOMORROW": (now_local + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        ),
    }

    ids: dict[str, int] = {}
    with ctx.app.state.session_factory() as db:
        for code, local_dt in specs.items():
            coupon = Coupon(
                code=code,
                type=CouponType.FULL_REDUCTION,
                threshold=10000,
                value=1000,
                expire_at=to_utc_naive(local_dt),
                enabled=True,
            )
            db.add(coupon)
            db.flush()
            ids[code] = coupon.id
        disabled = Coupon(
            code="FUTUREDISABLED",
            type=CouponType.FULL_REDUCTION,
            threshold=10000,
            value=1000,
            expire_at=to_utc_naive((now_local + timedelta(days=5))),
            enabled=False,
        )
        db.add(disabled)
        db.flush()
        ids["FUTUREDISABLED"] = disabled.id
        db.commit()

    def fetch(code: str) -> dict:
        response = ctx.client.get(f"/api/v1/coupons/{ids[code]}", headers=headers)
        assert response.status_code == 200
        return response.json()["data"]

    today = fetch("TODAY")
    assert today["is_expired"] is False
    assert today["usable"] is True

    yesterday = fetch("YESTERDAY")
    assert yesterday["is_expired"] is True
    assert yesterday["usable"] is False

    tomorrow = fetch("TOMORROW")
    assert tomorrow["is_expired"] is False
    assert tomorrow["usable"] is True

    disabled = fetch("FUTUREDISABLED")
    assert disabled["is_expired"] is False
    assert disabled["usable"] is False  # expired=false but disabled


# ---------------------------------------------------------------------------
# 11. Concurrent stock deduction never goes negative
# ---------------------------------------------------------------------------
def test_concurrent_stock_deduction_never_negative(ctx):
    headers = headers_for(ctx)
    product_id = ctx.product_ids["zero"]
    with ctx.app.state.session_factory() as db:
        product = db.get(Product, product_id)
        product.stock = 3
        db.commit()

    payload = {"items": [{"product_id": product_id, "quantity": 1}]}

    def place(index: int) -> int:
        with TestClient(ctx.app) as client:
            return client.post(
                "/api/v1/orders",
                json=payload,
                headers={**headers, "Idempotency-Key": f"stock-race-key-{index:02d}"},
            ).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(place, range(8)))

    assert sorted(statuses) == [201, 201, 201, 409, 409, 409, 409, 409], statuses
    with ctx.app.state.session_factory() as db:
        assert db.get(Product, product_id).stock == 0


# ---------------------------------------------------------------------------
# 12. Every write endpoint rejects VIEWER with 403
# ---------------------------------------------------------------------------
def test_every_write_endpoint_rejects_viewer(ctx):
    viewer = headers_for(ctx, "viewer@test.com", "Viewer12345")
    user_id = ctx.user_ids["viewer"]
    product_id = ctx.product_ids["unused"]
    order_id = ctx.order_ids[0]
    coupon_id = ctx.coupon_id
    category_id = ctx.category_ids["phone"]

    calls = [
        ("post", "/api/v1/users", {"json": {"email": "v@test.com", "password": "View12345", "nickname": "v"}}),
        ("patch", f"/api/v1/users/{user_id}", {"json": {"nickname": "v"}}),
        ("patch", f"/api/v1/users/{user_id}/status", {"json": {"status": "DISABLED"}}),
        ("post", f"/api/v1/users/{user_id}/reset-password", {"json": {"new_password": "View12345"}}),
        ("post", "/api/v1/users/batch-disable", {"json": {"ids": [user_id]}}),
        ("post", "/api/v1/categories", {"json": {"name": "v", "sort": 1}}),
        ("patch", f"/api/v1/categories/{category_id}", {"json": {"sort": 2}}),
        ("delete", f"/api/v1/categories/{category_id}", {}),
        ("post", "/api/v1/products", {"json": {"name": "v", "sku": "VIEW-999", "category_id": category_id, "price": 1, "stock": 1}}),
        ("patch", f"/api/v1/products/{product_id}", {"json": {"stock": 2}}),
        ("patch", f"/api/v1/products/{product_id}/status", {"json": {"status": "OFF_SALE"}}),
        ("delete", f"/api/v1/products/{product_id}", {}),
        ("post", "/api/v1/orders", {"json": {"items": [{"product_id": product_id, "quantity": 1}]}}),
        ("patch", f"/api/v1/orders/{order_id}/status", {"json": {"status": "PAID"}}),
        ("post", f"/api/v1/orders/{order_id}/refund", {"json": {}}),
        ("post", "/api/v1/coupons", {"json": {"code": "VIEW1", "type": "FULL_REDUCTION", "threshold": 100, "value": 10, "expire_at": "2027-12-31T00:00:00+00:00"}}),
        ("patch", f"/api/v1/coupons/{coupon_id}", {"json": {"enabled": False}}),
        ("patch", f"/api/v1/coupons/{coupon_id}/status", {"json": {"enabled": False}}),
        ("delete", f"/api/v1/coupons/{coupon_id}", {}),
        ("post", "/api/v1/uploads/product-image", {"files": {"file": ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")}}),
    ]

    for method, url, kwargs in calls:
        response = ctx.client.request(method, url, headers=viewer, **kwargs)
        assert response.status_code == 403, f"{method.upper()} {url} -> {response.status_code}"
        assert response.json()["message"] == "无权限执行此操作"


# ---------------------------------------------------------------------------
# 13. Disabled user: existing tokens are invalid immediately (401)
# ---------------------------------------------------------------------------
def test_disabled_user_token_is_rejected_with_401(ctx):
    admin = headers_for(ctx)
    operator_login = login(ctx.client, "operator@test.com", "Operator12345")
    operator = auth_headers(operator_login["access_token"])
    assert ctx.client.get("/api/v1/auth/me", headers=operator).status_code == 200

    disabled = ctx.client.patch(
        f"/api/v1/users/{ctx.user_ids['operator']}/status",
        json={"status": "DISABLED"},
        headers=admin,
    )
    assert disabled.status_code == 200

    assert ctx.client.get("/api/v1/auth/me", headers=operator).status_code == 401
    refresh = ctx.client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": operator_login["refresh_token"]},
    )
    assert refresh.status_code == 401
    assert refresh.json()["message"] == "账号已被禁用，请联系管理员"

    # Login itself still uses 403: the credentials are valid but the account is not.
    relogin = ctx.client.post(
        "/api/v1/auth/login",
        json={"email": "operator@test.com", "password": "Operator12345"},
    )
    assert relogin.status_code == 403


# ---------------------------------------------------------------------------
# 14. OPERATOR must not mutate an ADMIN-owned order (403)
# ---------------------------------------------------------------------------
def test_operator_cannot_modify_admin_owned_order(ctx):
    admin = headers_for(ctx)
    operator = headers_for(ctx, "operator@test.com", "Operator12345")

    admin_order = ctx.client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": ctx.product_ids["unused"], "quantity": 1}]},
        headers={**admin, "Idempotency-Key": "admin-own-order-01"},
    )
    assert admin_order.status_code == 201
    admin_order_id = admin_order.json()["data"]["id"]

    forbidden = ctx.client.patch(
        f"/api/v1/orders/{admin_order_id}/status",
        json={"status": "PAID"},
        headers=operator,
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["message"] == "无权操作管理员账号的订单"

    # Admin can still move it.
    allowed = ctx.client.patch(
        f"/api/v1/orders/{admin_order_id}/status",
        json={"status": "PAID"},
        headers=admin,
    )
    assert allowed.status_code == 200

    operator_order = ctx.client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": ctx.product_ids["unused"], "quantity": 1}]},
        headers={**operator, "Idempotency-Key": "operator-own-order-1"},
    )
    assert operator_order.status_code == 201
    own = ctx.client.patch(
        f"/api/v1/orders/{operator_order.json()['data']['id']}/status",
        json={"status": "PAID"},
        headers=operator,
    )
    assert own.status_code == 200
