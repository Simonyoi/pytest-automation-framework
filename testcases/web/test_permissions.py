import allure
from selenium.webdriver.common.by import By

from pages.order_page import OrderPage
from pages.product_page import ProductPage


@allure.feature("Web UI-权限")
class TestWebPermissions:

    @allure.story("VIEWER 商品页无写按钮")
    def test_viewer_product_readonly(self, viewer_driver, web_base_url):
        page = ProductPage(viewer_driver).open(web_base_url)
        assert page.is_displayed(page.by_testid("product_add_btn")) is False
        assert page.count((By.CSS_SELECTOR, '[data-testid^="product_edit_btn_"]')) == 0
        assert page.count((By.CSS_SELECTOR, '[data-testid^="product_delete_btn_"]')) == 0

    @allure.story("VIEWER 直接访问用户管理得到 403 页")
    def test_viewer_users_forbidden(self, viewer_driver, web_base_url):
        viewer_driver.get(f"{web_base_url}/users")
        forbidden = viewer_driver.find_element(By.CSS_SELECTOR, '[data-page="forbidden"]')
        assert forbidden.is_displayed()
        assert viewer_driver.find_element(By.CSS_SELECTOR, '[data-testid="forbidden_back_btn"]').is_displayed()

    @allure.story("OPERATOR 可见建单、无退款")
    def test_operator_order_actions(self, operator_driver, web_base_url):
        page = OrderPage(operator_driver).open(web_base_url)
        assert page.is_displayed(page.by_testid("order_create_btn")) is True
        assert page.has_any_refund_button() is False
