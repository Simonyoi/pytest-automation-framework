from .conftest import auth_headers, login


def test_dashboard_numbers_match_real_data(ctx):
    token = login(ctx.client, "admin@test.com", "Admin12345")["access_token"]
    headers = auth_headers(token)
    summary = ctx.client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()["data"]
    assert data["today_order_count"] == 2
    assert data["today_gmv"] == 30000
    assert data["total_products"] == 4
    assert data["low_stock_threshold"] == 10
    assert data["low_stock_count"] == 3
    assert len(data["low_stock_products"]) == 3

    products = ctx.client.get("/api/v1/products?page=1&page_size=100", headers=headers)
    assert products.json()["data"]["total"] == data["total_products"]

    low_stock = ctx.client.get(
        "/api/v1/products?status=ON_SALE&sort_by=stock&sort_order=asc&page_size=100",
        headers=headers,
    )
    low_count = len(
        [item for item in low_stock.json()["data"]["items"] if item["stock"] <= 10]
    )
    assert low_count == data["low_stock_count"]


def test_refund_updates_dashboard_gmv(ctx):
    token = login(ctx.client, "admin@test.com", "Admin12345")["access_token"]
    headers = auth_headers(token)
    refunded = ctx.client.post(
        f"/api/v1/orders/{ctx.order_ids[0]}/refund",
        json={"reason": "看板一致性测试"},
        headers=headers,
    )
    assert refunded.status_code == 200
    summary = ctx.client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary.json()["data"]["today_gmv"] == 20000


def test_viewer_can_read_dashboard(ctx):
    token = login(ctx.client, "viewer@test.com", "Viewer12345")["access_token"]
    response = ctx.client.get("/api/v1/dashboard/summary", headers=auth_headers(token))
    assert response.status_code == 200
    assert response.json()["message"] == "看板数据加载成功"


def test_openapi_contains_versioned_paths(ctx):
    schema = ctx.client.get("/openapi.json").json()
    assert "/api/v1/auth/login" in schema["paths"]
    assert "/api/v1/products" in schema["paths"]
    assert "/api/v1/orders/{order_id}/refund" in schema["paths"]
    assert "/api/v1/dashboard/summary" in schema["paths"]
