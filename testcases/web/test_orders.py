import allure
import pytest

from pages.order_page import OrderPage


@allure.feature("Web UI-订单")
class TestOrders:

    @allure.story("列表就绪与详情抽屉")
    @pytest.mark.smoke
    def test_list_and_detail(self, admin_driver, web_base_url):
        page = OrderPage(admin_driver).open(web_base_url)
        assert page.total() == 5
        page.open_detail(1)
        # 抽屉 data-state 就绪与明细表渲染之间有极短间隔，直接查 text 会等待可见
        page.wait_detail_contains("PHONE-001")

    @allure.story("ADMIN 可见退款入口")
    def test_admin_sees_refund(self, admin_driver, web_base_url):
        page = OrderPage(admin_driver).open(web_base_url)
        assert page.refund_visible(2) is True

    @allure.story("OPERATOR 可见建单但无退款入口")
    def test_operator_buttons(self, operator_driver, web_base_url):
        page = OrderPage(operator_driver).open(web_base_url)
        assert page.is_displayed(page.by_testid("order_create_btn"))
        assert page.has_any_refund_button() is False

