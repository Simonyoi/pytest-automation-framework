import uuid

import allure
import pytest

from common.base_api import BaseApi
from common.read_data import get_test_data

INVALID = get_test_data("api/coupon_data.yaml")["invalid_cases"]


def unique_code():
    return "T" + uuid.uuid4().hex[:8].upper()


def coupon_payload(code, **overrides):
    payload = {
        "code": code,
        "type": "FULL_REDUCTION",
        "threshold": 10000,
        "value": 1000,
        "expire_at": "2030-12-31T00:00:00+08:00",
        "enabled": True,
    }
    payload.update(overrides)
    return payload


@allure.feature("接口-优惠券")
class TestCoupons:

    @allure.story("固定数据集的两张券：有效 / 已过期")
    @pytest.mark.smoke
    def test_expiry_rule(self, coupon_api):
        items = BaseApi.data(coupon_api.list(page_size=100))["items"]
        by_code = {item["code"]: item for item in items}
        assert set(by_code) == {"VALID100", "EXPIRED100"}

        assert by_code["VALID100"]["usable"] is True
        assert by_code["VALID100"]["is_expired"] is False
        assert by_code["EXPIRED100"]["usable"] is False
        assert by_code["EXPIRED100"]["is_expired"] is True

    @allure.story("编码重复返回 409")
    def test_duplicate_code(self, coupon_api):
        resp = coupon_api.create(coupon_payload("VALID100"))
        BaseApi.error(resp, 409, "优惠券编码已存在")

    @allure.story("面值与编码校验")
    @pytest.mark.parametrize("case", INVALID, ids=[c["name"] for c in INVALID])
    def test_invalid_payload(self, coupon_api, case):
        resp = coupon_api.create(case["payload"])
        BaseApi.error(resp, case["expect_status"])

    @allure.story("新增、编辑、启停、删除")
    def test_crud(self, coupon_api):
        code = unique_code()
        created = BaseApi.data(coupon_api.create(coupon_payload(code)), 201)
        try:
            assert created["usable"] is True

            updated = BaseApi.data(coupon_api.update(created["id"], {"value": 500}))
            assert updated["value"] == 500

            toggled = BaseApi.data(coupon_api.update_status(created["id"], False))
            assert toggled["enabled"] is False
            assert toggled["usable"] is False
        finally:
            assert coupon_api.remove(created["id"]).status_code == 200

        BaseApi.error(coupon_api.detail(created["id"]), 404, "优惠券不存在")

    @allure.story("VIEWER 不能写优惠券")
    def test_viewer_forbidden(self, viewer_client):
        resp = viewer_client.post("/coupons", json=coupon_payload(unique_code()))
        BaseApi.error(resp, 403, "无权限执行此操作")
