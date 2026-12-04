import allure
import pytest

from common.base_api import BaseApi


def write_calls(ctx):
    uid, pid, oid, cid, cat = (
        ctx["user_id"], ctx["product_id"], ctx["order_id"], ctx["coupon_id"], ctx["category_id"],
    )
    return [
        ("post", "/users", {"json": {"email": "perm@test.com", "password": "Perm12345", "nickname": "p"}}),
        ("patch", f"/users/{uid}", {"json": {"nickname": "p"}}),
        ("patch", f"/users/{uid}/status", {"json": {"status": "DISABLED"}}),
        ("post", f"/users/{uid}/reset-password", {"json": {"new_password": "Perm12345"}}),
        ("post", "/users/batch-disable", {"json": {"ids": [uid]}}),
        ("post", "/categories", {"json": {"name": "perm-cat", "sort": 1}}),
        ("patch", f"/categories/{cat}", {"json": {"sort": 2}}),
        ("delete", f"/categories/{cat}", {}),
        ("post", "/products", {"json": {"name": "perm", "sku": "PERM-001", "category_id": cat, "price": 1, "stock": 1}}),
        ("patch", f"/products/{pid}", {"json": {"stock": 2}}),
        ("patch", f"/products/{pid}/status", {"json": {"status": "OFF_SALE"}}),
        ("delete", f"/products/{pid}", {}),
        ("post", "/orders", {"json": {"items": [{"product_id": pid, "quantity": 1}]}}),
        ("patch", f"/orders/{oid}/status", {"json": {"status": "PAID"}}),
        ("post", f"/orders/{oid}/refund", {"json": {}}),
        ("post", "/coupons", {"json": {"code": "PERM1", "type": "FULL_REDUCTION", "threshold": 100, "value": 10, "expire_at": "2030-12-31T00:00:00+08:00"}}),
        ("patch", f"/coupons/{cid}", {"json": {"enabled": False}}),
        ("patch", f"/coupons/{cid}/status", {"json": {"enabled": False}}),
        ("delete", f"/coupons/{cid}", {}),
        ("post", "/uploads/product-image", {"files": {"file": ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")}}),
    ]


@allure.feature("接口-权限")
class TestPermissions:

    @allure.story("VIEWER 调用全部写接口均为 403")
    @pytest.mark.parametrize("index", range(20))
    def test_viewer_write_forbidden(self, viewer_client, index):
        ctx = {"user_id": 3, "product_id": 5, "order_id": 1, "coupon_id": 1, "category_id": 1}
        method, path, kwargs = write_calls(ctx)[index]
        resp = getattr(viewer_client, method)(path, **kwargs)
        BaseApi.error(resp, 403, "无权限执行此操作")

    @allure.story("OPERATOR 不能访问用户管理")
    def test_operator_user_admin(self, operator_client):
        BaseApi.error(operator_client.get("/users"), 403)

    @allure.story("OPERATOR 不能退款")
    def test_operator_refund(self, operator_client):
        BaseApi.error(operator_client.post("/orders/3/refund", json={}), 403)
