import uuid

import allure
import pytest

from common.base_api import BaseApi
from common.read_data import get_test_data

ILLEGAL = get_test_data("api/order_data.yaml")["illegal_transitions"]


def create_order(order_api, product_id=7, quantity=1):
    payload = {"items": [{"product_id": product_id, "quantity": quantity}]}
    return BaseApi.data(order_api.create(payload), 201)


@allure.feature("接口-订单")
class TestOrders:

    @allure.story("分页与状态筛选")
    @pytest.mark.smoke
    def test_list_and_filter(self, order_api):
        data = BaseApi.data(order_api.list(page=1, page_size=10))
        assert data["total"] == 5
        assert {item["status"] for item in data["items"]} == {
            "PENDING_PAID", "PAID", "SHIPPED", "COMPLETED", "REFUNDED",
        }

        paid = BaseApi.data(order_api.list(status="PAID"))
        assert paid["total"] == 1
        assert paid["items"][0]["id"] == 2

    @allure.story("详情包含买家与明细")
    def test_detail(self, order_api):
        order = BaseApi.data(order_api.detail(1))
        assert order["status"] == "PENDING_PAID"
        assert order["user_email"]
        assert order["items"] and order["items"][0]["product_sku"]

    @allure.story("合法流转：PENDING_PAID → PAID → SHIPPED → COMPLETED")
    @pytest.mark.smoke
    def test_legal_transitions(self, order_api):
        order = create_order(order_api)
        for target in ("PAID", "SHIPPED", "COMPLETED"):
            updated = BaseApi.data(order_api.update_status(order["id"], target))
            assert updated["status"] == target
        assert BaseApi.data(order_api.detail(order["id"]))["status"] == "COMPLETED"

    @allure.story("非法流转返回 422（含流转明细）")
    @pytest.mark.parametrize("from_status,to_status", ILLEGAL,
                             ids=[f"{a}->{b}" for a, b in ILLEGAL])
    def test_illegal_transitions(self, order_api, from_status, to_status):
        status_to_id = {"PENDING_PAID": 1, "PAID": 2, "COMPLETED": 4, "REFUNDED": 5}
        resp = order_api.update_status(status_to_id[from_status], to_status)
        body = BaseApi.error(resp, 422)
        assert "非法的订单状态流转" in body["message"]

    @allure.story("同一状态重复流转返回 409")
    def test_same_status_conflict(self, order_api):
        resp = order_api.update_status(4, "COMPLETED")
        BaseApi.error(resp, 409, "订单已处于该状态")

    @allure.story("退款仅 ADMIN：OPERATOR 403")
    def test_refund_admin_only(self, order_api, operator_client):
        assert operator_client.post("/orders/3/refund", json={}).status_code == 403

        refunded = BaseApi.data(order_api.refund(3, "自动化退款"))
        assert refunded["status"] == "REFUNDED"
        assert refunded["refund_reason"] == "自动化退款"

        again = order_api.refund(3)
        BaseApi.error(again, 409, "订单已退款")

    @allure.story("OPERATOR 不能修改 ADMIN 名下订单")
    def test_operator_cannot_modify_admin_order(self, order_api, operator_client):
        order = create_order(order_api)  # ADMIN 自己下单
        resp = operator_client.patch(f"/orders/{order['id']}/status", json={"status": "PAID"})
        BaseApi.error(resp, 403, "无权操作管理员账号的订单")

    @allure.story("零库存商品下单返回 409")
    def test_out_of_stock(self, order_api):
        resp = order_api.create({"items": [{"product_id": 2, "quantity": 1}]})
        BaseApi.error(resp, 409, "库存不足")

    @allure.story("下单用户不存在 / 禁用")
    def test_customer_errors(self, order_api):
        missing = order_api.create({"user_id": 999999, "items": [{"product_id": 7, "quantity": 1}]})
        BaseApi.error(missing, 404, "下单用户不存在")

        disabled = order_api.create({"user_id": 4, "items": [{"product_id": 7, "quantity": 1}]})
        BaseApi.error(disabled, 403, "下单用户已被禁用")
