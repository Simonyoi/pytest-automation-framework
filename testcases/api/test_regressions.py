import uuid
from datetime import datetime, timedelta, timezone

import allure
import pytest

from api.auth_api import AuthApi
from common.base_api import BaseApi

APP_TZ = timezone(timedelta(hours=8))


def unique(prefix):
    return prefix + uuid.uuid4().hex[:6].upper()


@allure.feature("接口-回归不变量")
class TestInvariants:

    @allure.story("优惠券在到期日当天仍可用")
    def test_coupon_usable_on_expiry_day(self, coupon_api):
        expire_at = datetime.now(APP_TZ).replace(
            hour=23, minute=59, second=59, microsecond=0
        )
        created = BaseApi.data(
            coupon_api.create(
                {
                    "code": unique("DAY"),
                    "type": "FULL_REDUCTION",
                    "threshold": 10000,
                    "value": 1000,
                    "expire_at": expire_at.isoformat(),
                    "enabled": True,
                }
            ),
            201,
        )
        try:
            assert created["is_expired"] is False, (
                f"到期日当天被判定为已过期: expire_at={created['expire_at']}"
            )
            assert created["usable"] is True
        finally:
            coupon_api.remove(created["id"])

    @allure.story("退款后库存回滚到下单前")
    def test_refund_returns_stock(self, product_api, order_api):
        products = BaseApi.data(product_api.list(page_size=100))["items"]
        product = next(item for item in products if item["sku"] == "KITCHEN-001")
        stock_before = product["stock"]

        order = BaseApi.data(
            order_api.create(
                {"items": [{"product_id": product["id"], "quantity": 2}]}
            ),
            201,
        )
        stock_after_create = BaseApi.data(product_api.detail(product["id"]))["stock"]
        assert stock_after_create == stock_before - 2

        BaseApi.data(order_api.update_status(order["id"], "PAID"))
        BaseApi.data(order_api.refund(order["id"], "库存回滚回归"))

        stock_after_refund = BaseApi.data(product_api.detail(product["id"]))["stock"]
        assert stock_after_refund == stock_before, (
            f"退款后库存未回滚: 下单前 {stock_before}，退款后 {stock_after_refund}"
        )

    @allure.story("禁用用户后旧 access token 立即失效")
    def test_disabled_token_is_rejected(self, auth_api, user_api, api_base_url, api_timeout):
        login = BaseApi.data(
            auth_api.login("viewer@test.com", "Viewer@123")
        )
        viewer_token = login["access_token"]
        viewer = next(
            user
            for user in BaseApi.data(user_api.list(page_size=100))["items"]
            if user["email"] == "viewer@test.com"
        )

        client = AuthApi(api_base_url, timeout=api_timeout, token=viewer_token)
        try:
            assert client.me().status_code == 200
            BaseApi.data(user_api.update_status(viewer["id"], "DISABLED"))

            rejected = client.me()
            assert rejected.status_code == 401, (
                f"账号被禁用后旧 token 仍可访问: {rejected.status_code} {rejected.text[:200]}"
            )
        finally:
            user_api.update_status(viewer["id"], "ACTIVE")
            client.close()

    @allure.story("订单金额按分精确计算（非整元价格）")
    def test_order_total_keeps_cents(self, product_api, order_api):
        product = BaseApi.data(
            product_api.create(
                {
                    "name": "精度回归商品",
                    "sku": unique("PRICE"),
                    "category_id": 1,
                    "price": 1999,
                    "stock": 5,
                }
            ),
            201,
        )
        order = BaseApi.data(
            order_api.create(
                {"items": [{"product_id": product["id"], "quantity": 1}]}
            ),
            201,
        )
        assert order["total_amount"] == 1999, (
            f"订单金额精度错误: 期望 1999，实际 {order['total_amount']}"
        )
        assert sum(item["unit_price"] * item["quantity"] for item in order["items"]) == 1999
