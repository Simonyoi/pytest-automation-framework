from .conftest import auth_headers, login


def headers_for(ctx, email="admin@test.com", password="Admin12345"):
    return auth_headers(login(ctx.client, email, password)["access_token"])


def product_body(ctx, **overrides):
    body = {
        "name": "新商品",
        "sku": "NEW-001",
        "category_id": ctx.category_ids["phone"],
        "price": 9900,
        "stock": 20,
        "status": "ON_SALE",
        "description": "测试商品",
    }
    body.update(overrides)
    return body


def test_product_create_validation_and_duplicate_sku(ctx):
    headers = headers_for(ctx)

    zero_price = ctx.client.post(
        "/api/v1/products", json=product_body(ctx, price=0), headers=headers
    )
    assert zero_price.status_code == 422

    negative_stock = ctx.client.post(
        "/api/v1/products", json=product_body(ctx, stock=-1), headers=headers
    )
    assert negative_stock.status_code == 422

    float_stock = ctx.client.post(
        "/api/v1/products", json=product_body(ctx, stock=1.5), headers=headers
    )
    assert float_stock.status_code == 422

    injection = ctx.client.post(
        "/api/v1/products",
        json=product_body(ctx, name="x'; DROP TABLE users; --"),
        headers=headers,
    )
    assert injection.status_code == 422

    too_long = ctx.client.post(
        "/api/v1/products", json=product_body(ctx, name="商" * 101), headers=headers
    )
    assert too_long.status_code == 422

    duplicate = ctx.client.post(
        "/api/v1/products", json=product_body(ctx, sku="TEST-001"), headers=headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "SKU 已存在"


def test_product_create_idempotency_update_and_status(ctx):
    headers = headers_for(ctx)
    idem = {"Idempotency-Key": "product-create-key-0001"}
    created = ctx.client.post("/api/v1/products", json=product_body(ctx), headers={**headers, **idem})
    assert created.status_code == 201
    product = created.json()["data"]
    assert product["sku"] == "NEW-001"

    duplicate = ctx.client.post(
        "/api/v1/products", json=product_body(ctx), headers={**headers, **idem}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "请勿重复提交"

    updated = ctx.client.patch(
        f"/api/v1/products/{product['id']}",
        json={"price": 12000, "stock": 8, "description": None},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["price"] == 12000
    assert updated.json()["data"]["description"] is None

    toggled = ctx.client.patch(
        f"/api/v1/products/{product['id']}/status",
        json={"status": "OFF_SALE"},
        headers=headers,
    )
    assert toggled.status_code == 200
    assert toggled.json()["data"]["status"] == "OFF_SALE"


def test_product_delete_referenced_conflict_and_success(ctx):
    headers = headers_for(ctx)
    referenced = ctx.client.delete(
        f"/api/v1/products/{ctx.product_ids['phone']}", headers=headers
    )
    assert referenced.status_code == 409
    assert referenced.json()["message"] == "该商品已被订单引用，无法删除"

    deleted = ctx.client.delete(
        f"/api/v1/products/{ctx.product_ids['unused']}", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted"] is True


def test_category_tree_parent_cycle_and_delete_restriction(ctx):
    headers = headers_for(ctx)
    tree = ctx.client.get("/api/v1/categories", headers=headers)
    assert tree.status_code == 200
    assert tree.json()["data"][0]["children"][0]["name"] == "手机"

    cycle = ctx.client.patch(
        f"/api/v1/categories/{ctx.category_ids['root']}",
        json={"parent_id": ctx.category_ids["phone"]},
        headers=headers,
    )
    assert cycle.status_code == 422

    root_delete = ctx.client.delete(
        f"/api/v1/categories/{ctx.category_ids['root']}", headers=headers
    )
    assert root_delete.status_code == 409
    assert root_delete.json()["message"] == "分类下存在子分类，无法删除"

    phone_delete = ctx.client.delete(
        f"/api/v1/categories/{ctx.category_ids['phone']}", headers=headers
    )
    assert phone_delete.status_code == 409
    assert phone_delete.json()["message"] == "分类下存在商品，无法删除"


def test_image_upload_validation_and_static_serving(ctx):
    headers = headers_for(ctx)
    invalid = ctx.client.post(
        "/api/v1/uploads/product-image",
        files={"file": ("bad.svg", b"<svg></svg>", "image/svg+xml")},
        headers=headers,
    )
    assert invalid.status_code == 422

    too_large = ctx.client.post(
        "/api/v1/uploads/product-image",
        files={"file": ("large.png", b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024), "image/png")},
        headers=headers,
    )
    assert too_large.status_code == 422

    png = b"\x89PNG\r\n\x1a\n" + b"0" * 128
    uploaded = ctx.client.post(
        "/api/v1/uploads/product-image",
        files={"file": ("ok.png", png, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 200
    data = uploaded.json()["data"]
    assert data["url"].startswith("/uploads/")
    static = ctx.client.get(data["url"])
    assert static.status_code == 200
    assert static.content == png


def test_viewer_is_read_only_and_operator_can_write_products(ctx):
    viewer_headers = headers_for(ctx, "viewer@test.com", "Viewer12345")
    read = ctx.client.get("/api/v1/products", headers=viewer_headers)
    assert read.status_code == 200

    forbidden = ctx.client.post(
        "/api/v1/products",
        json=product_body(ctx, sku="VIEW-001"),
        headers={**viewer_headers, "Idempotency-Key": "viewer-product-key-01"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["message"] == "无权限执行此操作"

    operator_headers = headers_for(ctx, "operator@test.com", "Operator12345")
    allowed = ctx.client.post(
        "/api/v1/products",
        json=product_body(ctx, sku="OP-001"),
        headers={**operator_headers, "Idempotency-Key": "op-product-key-0001"},
    )
    assert allowed.status_code == 201
