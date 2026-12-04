from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.models import Product

from .conftest import auth_headers, login


def headers_for(ctx, email="admin@test.com", password="Admin12345"):
    return auth_headers(login(ctx.client, email, password)["access_token"])


def test_order_list_filters_pagination_and_reverse_dates(ctx):
    headers = headers_for(ctx)
    listed = ctx.client.get("/api/v1/orders?page=1&page_size=10", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] == 2

    overflow = ctx.client.get("/api/v1/orders?page=999", headers=headers)
    assert overflow.status_code == 200
    assert overflow.json()["data"]["items"] == []

    paid = ctx.client.get("/api/v1/orders?status=PAID", headers=headers)
    assert paid.status_code == 200
    assert paid.json()["data"]["total"] == 1

    reversed_dates = ctx.client.get(
        "/api/v1/orders?start_date=2026-12-31&end_date=2026-01-01", headers=headers
    )
    assert reversed_dates.status_code == 422
    assert reversed_dates.json()["message"] == "开始日期不能晚于结束日期"

    injection = ctx.client.get("/api/v1/orders", params={"q": "' OR 1=1"}, headers=headers)
    assert injection.status_code == 422


def test_create_order_idempotency_and_stock_deduction(ctx):
    headers = headers_for(ctx)
    payload = {"items": [{"product_id": ctx.product_ids["headphones"], "quantity": 1}]}
    key = {"Idempotency-Key": "order-create-key-0001"}

    created = ctx.client.post("/api/v1/orders", json=payload, headers={**headers, **key})
    assert created.status_code == 201
    order = created.json()["data"]
    assert order["status"] == "PENDING_PAID"
    assert order["total_amount"] == 5000

    after_first = ctx.client.get(
        f"/api/v1/products/{ctx.product_ids['headphones']}", headers=headers
    )
    assert after_first.json()["data"]["stock"] == 2

    duplicate = ctx.client.post("/api/v1/orders", json=payload, headers={**headers, **key})
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "请勿重复提交"

    after_duplicate = ctx.client.get(
        f"/api/v1/products/{ctx.product_ids['headphones']}", headers=headers
    )
    assert after_duplicate.json()["data"]["stock"] == 2


def test_create_order_insufficient_stock_is_409_and_stock_unchanged(ctx):
    headers = headers_for(ctx)
    payload = {"items": [{"product_id": ctx.product_ids["headphones"], "quantity": 99}]}
    response = ctx.client.post(
        "/api/v1/orders",
        json=payload,
        headers={**headers, "Idempotency-Key": "order-insufficient-01"},
    )
    assert response.status_code == 409
    assert "库存不足" in response.json()["message"]

    product = ctx.client.get(
        f"/api/v1/products/{ctx.product_ids['headphones']}", headers=headers
    )
    assert product.json()["data"]["stock"] == 3


def test_invalid_transition_refund_and_stock_restore(ctx):
    headers = headers_for(ctx)
    order_id = ctx.order_ids[0]

    invalid = ctx.client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "PENDING_PAID"},
        headers=headers,
    )
    assert invalid.status_code == 422
    assert "非法的订单状态流转" in invalid.json()["message"]

    shipped = ctx.client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "SHIPPED"},
        headers=headers,
    )
    assert shipped.status_code == 200

    completed = ctx.client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "COMPLETED"},
        headers=headers,
    )
    assert completed.status_code == 200

    before = ctx.client.get(f"/api/v1/products/{ctx.product_ids['phone']}", headers=headers)
    stock_before = before.json()["data"]["stock"]

    refunded = ctx.client.post(
        f"/api/v1/orders/{order_id}/refund", json={"reason": "用户申请退款"}, headers=headers
    )
    assert refunded.status_code == 200
    assert refunded.json()["data"]["status"] == "REFUNDED"

    after = ctx.client.get(f"/api/v1/products/{ctx.product_ids['phone']}", headers=headers)
    assert after.json()["data"]["stock"] == stock_before + 1

    again = ctx.client.post(f"/api/v1/orders/{order_id}/refund", json={}, headers=headers)
    assert again.status_code == 409
    assert again.json()["message"] == "订单已退款，请勿重复操作"


def test_viewer_cannot_create_or_refund_orders(ctx):
    viewer_headers = headers_for(ctx, "viewer@test.com", "Viewer12345")
    create = ctx.client.post(
        "/api/v1/orders",
        json={"items": [{"product_id": ctx.product_ids["unused"], "quantity": 1}]},
        headers={**viewer_headers, "Idempotency-Key": "viewer-order-key-01"},
    )
    assert create.status_code == 403

    refund = ctx.client.post(
        f"/api/v1/orders/{ctx.order_ids[0]}/refund", json={}, headers=viewer_headers
    )
    assert refund.status_code == 403


def test_concurrent_stock_deduction_never_negative(ctx):
    headers = headers_for(ctx)
    with ctx.app.state.session_factory() as db:
        product = db.get(Product, ctx.product_ids["zero"])
        product.stock = 1
        db.commit()

    payload = {"items": [{"product_id": ctx.product_ids["zero"], "quantity": 1}]}

    def place(index: int) -> int:
        with TestClient(ctx.app) as client:
            response = client.post(
                "/api/v1/orders",
                json=payload,
                headers={
                    **headers,
                    "Idempotency-Key": f"concurrent-order-key-{index}",
                },
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(place, [1, 2]))

    assert sorted(statuses) == [201, 409]
    with ctx.app.state.session_factory() as db:
        product = db.get(Product, ctx.product_ids["zero"])
        assert product.stock == 0


def test_order_date_filter_matches_today(ctx):
    headers = headers_for(ctx)
    today = datetime.now(timezone(timedelta(hours=8))).date()
    yesterday = (today - timedelta(days=1)).isoformat()
    tomorrow = (today + timedelta(days=1)).isoformat()
    response = ctx.client.get(
        f"/api/v1/orders?start_date={yesterday}&end_date={tomorrow}", headers=headers
    )
    assert response.status_code == 200
    assert response.json()["data"]["total"] == 2
