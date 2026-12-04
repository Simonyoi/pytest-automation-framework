from datetime import datetime, timedelta, timezone

from .conftest import auth_headers, login


def headers_for(ctx, email="admin@test.com", password="Admin12345"):
    return auth_headers(login(ctx.client, email, password)["access_token"])


def coupon_body(**overrides):
    body = {
        "code": "NEW20",
        "type": "FULL_REDUCTION",
        "threshold": 20000,
        "value": 2000,
        "expire_at": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        "enabled": True,
    }
    body.update(overrides)
    return body


def test_coupon_create_conflict_and_value_validation(ctx):
    headers = headers_for(ctx)
    duplicate = ctx.client.post(
        "/api/v1/coupons",
        json=coupon_body(code="SAVE10"),
        headers={**headers, "Idempotency-Key": "coupon-dup-key-0001"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "优惠券编码已存在"

    discount_too_large = ctx.client.post(
        "/api/v1/coupons",
        json=coupon_body(code="BAD90", type="DISCOUNT", threshold=0, value=100),
        headers={**headers, "Idempotency-Key": "coupon-bad-key-0001"},
    )
    assert discount_too_large.status_code == 422

    reduction_too_large = ctx.client.post(
        "/api/v1/coupons",
        json=coupon_body(code="BAD20", threshold=20000, value=20000),
        headers={**headers, "Idempotency-Key": "coupon-bad-key-0002"},
    )
    assert reduction_too_large.status_code == 422


def test_coupon_crud_idempotency_toggle_and_delete(ctx):
    headers = headers_for(ctx)
    idem = {"Idempotency-Key": "coupon-create-key-01"}
    created = ctx.client.post("/api/v1/coupons", json=coupon_body(code="new20"), headers={**headers, **idem})
    assert created.status_code == 201
    coupon = created.json()["data"]
    assert coupon["code"] == "NEW20"

    duplicate_submit = ctx.client.post(
        "/api/v1/coupons", json=coupon_body(code="new20"), headers={**headers, **idem}
    )
    assert duplicate_submit.status_code == 409
    assert duplicate_submit.json()["message"] == "请勿重复提交"

    conflict_update = ctx.client.patch(
        f"/api/v1/coupons/{coupon['id']}",
        json={"code": "SAVE10"},
        headers=headers,
    )
    assert conflict_update.status_code == 409

    updated = ctx.client.patch(
        f"/api/v1/coupons/{coupon['id']}",
        json={"threshold": 30000, "value": 3000},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["value"] == 3000

    toggled = ctx.client.patch(
        f"/api/v1/coupons/{coupon['id']}/status",
        json={"enabled": False},
        headers=headers,
    )
    assert toggled.status_code == 200
    assert toggled.json()["data"]["enabled"] is False

    deleted = ctx.client.delete(f"/api/v1/coupons/{coupon['id']}", headers=headers)
    assert deleted.status_code == 200
    missing = ctx.client.get(f"/api/v1/coupons/{coupon['id']}", headers=headers)
    assert missing.status_code == 404


def test_coupon_list_overflow_and_viewer_forbidden(ctx):
    admin_headers = headers_for(ctx)
    overflow = ctx.client.get("/api/v1/coupons?page=999", headers=admin_headers)
    assert overflow.status_code == 200
    assert overflow.json()["data"]["items"] == []

    injection = ctx.client.get(
        "/api/v1/coupons", params={"q": "' OR 1=1 --"}, headers=admin_headers
    )
    assert injection.status_code == 422

    viewer_headers = headers_for(ctx, "viewer@test.com", "Viewer12345")
    assert ctx.client.get("/api/v1/coupons", headers=viewer_headers).status_code == 200
    forbidden = ctx.client.post(
        "/api/v1/coupons",
        json=coupon_body(code="VIEW20"),
        headers={**viewer_headers, "Idempotency-Key": "viewer-coupon-key-01"},
    )
    assert forbidden.status_code == 403
