import uuid

import allure
import pytest

from common.base_api import BaseApi
from pages.product_page import ProductPage


def unique_sku():
    return "UI" + uuid.uuid4().hex[:8].upper()


@allure.feature("Web UI-商品")
class TestProducts:

    @allure.story("列表就绪、总数与列锚点")
    @pytest.mark.smoke
    def test_list(self, admin_driver, web_base_url):
        page = ProductPage(admin_driver).open(web_base_url)
        assert page.total() == 10
        assert "星耀手机 Pro" in page.row_cell(1, "name")
        assert "PHONE-001" in page.row_cell(1, "name")

    @allure.story("按下架状态筛选")
    def test_filter_off_sale(self, admin_driver, web_base_url):
        page = ProductPage(admin_driver).open(web_base_url)
        page.filter_status("OFF_SALE")
        assert page.total() == 1
        assert "城市通勤双肩包" in page.row_cell(10, "name")

    @allure.story("新增后删除（UI 全链路 + API 校验）")
    def test_create_and_delete(self, admin_driver, admin_client, web_base_url):
        sku = unique_sku()
        page = ProductPage(admin_driver).open(web_base_url)
        page.add().fill("UI 自动化商品", sku, "12.50", "3").submit()
        page.wait_toast("success", "商品创建成功")
        page.wait_modal("product_modal", "closed")

        found = BaseApi.data(admin_client.get("/products", params={"q": sku}))["items"]
        assert len(found) == 1
        product_id = found[0]["id"]

        page.delete(product_id)
        missing = admin_client.get(f"/products/{product_id}")
        assert missing.status_code == 404
