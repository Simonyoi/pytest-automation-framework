import uuid

import allure
import pytest

from common.base_api import BaseApi
from common.read_data import get_test_data

INVALID = get_test_data("api/product_data.yaml")["create_invalid_cases"]


def unique_sku():
    return "T" + uuid.uuid4().hex[:10].upper()


def product_payload(category_id, sku, **overrides):
    payload = {
        "name": "自动化测试商品",
        "sku": sku,
        "category_id": category_id,
        "price": 1999,
        "stock": 5,
    }
    payload.update(overrides)
    return payload


@allure.feature("接口-商品")
class TestProducts:

    @allure.story("分页结构与总数")
    @pytest.mark.smoke
    def test_list_shape(self, product_api):
        data = BaseApi.data(product_api.list(page=1, page_size=10))
        assert set(data) == {"items", "total", "page", "page_size"}
        assert data["total"] == 10
        assert len(data["items"]) == 10

    @allure.story("分页越界返回空 items 且 total 正确")
    def test_pagination_overflow(self, product_api):
        data = BaseApi.data(product_api.list(page=999, page_size=10))
        assert data["items"] == []
        assert data["total"] == 10
        assert data["page"] == 999

    @allure.story("按下架状态筛选")
    def test_filter_off_sale(self, product_api):
        data = BaseApi.data(product_api.list(status="OFF_SALE"))
        assert data["total"] == 1
        assert data["items"][0]["sku"] == "FASHION-003"

    @allure.story("按价格升序排序")
    def test_sort_by_price(self, product_api):
        items = BaseApi.data(product_api.list(sort_by="price", sort_order="asc"))["items"]
        prices = [item["price"] for item in items]
        assert prices == sorted(prices)

    @allure.story("新增后删除（唯一 SKU）")
    @pytest.mark.smoke
    def test_create_and_delete(self, product_api, category_api):
        category_id = BaseApi.data(category_api.tree())[0]["id"]
        sku = unique_sku()
        created = BaseApi.data(product_api.create(product_payload(category_id, sku)), 201)
        try:
            assert created["sku"] == sku
            assert BaseApi.data(product_api.detail(created["id"]))["sku"] == sku
        finally:
            deleted = product_api.remove(created["id"])
            assert deleted.status_code == 200

        missing = product_api.detail(created["id"])
        BaseApi.error(missing, 404, "商品不存在")

    @allure.story("重复 SKU 返回 409")
    def test_duplicate_sku(self, product_api, category_api):
        category_id = BaseApi.data(category_api.tree())[0]["id"]
        resp = product_api.create(product_payload(category_id, "PHONE-001"))
        BaseApi.error(resp, 409, "SKU 已存在")

    @allure.story("删除被订单引用的商品返回 409 且给出原因")
    def test_delete_referenced(self, product_api):
        resp = product_api.remove(1)
        BaseApi.error(resp, 409, "该商品已被订单引用，无法删除")

    @allure.story("分类不存在返回 404")
    def test_category_not_found(self, product_api):
        resp = product_api.create(product_payload(999999, unique_sku()))
        BaseApi.error(resp, 404, "商品分类不存在")

    @allure.story("字段级校验")
    @pytest.mark.parametrize("case", INVALID, ids=[c["name"] for c in INVALID])
    def test_field_validation(self, product_api, case):
        resp = product_api.update(1, case["patch"])
        body = BaseApi.error(resp, 422)
        locs = {item["loc"] for item in body["data"]["errors"]}
        assert case["expect_field"] in locs, f"{locs} 不含 {case['expect_field']}"

    @allure.story("超长名称（>255）被拒绝")
    def test_overlong_name(self, product_api):
        resp = product_api.update(1, {"name": "长" * 300})
        body = BaseApi.error(resp, 422)
        assert "body.name" in {item["loc"] for item in body["data"]["errors"]}

    @allure.story("VIEWER 不能写商品")
    def test_viewer_forbidden(self, viewer_client):
        resp = viewer_client.post("/products", json=product_payload(1, unique_sku()))
        BaseApi.error(resp, 403, "无权限执行此操作")
