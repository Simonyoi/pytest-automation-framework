"""订单管理：列表 / 详情抽屉 / 退款入口"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class OrderPage(BasePage):
    def open(self, base_url, query=""):
        self.driver.get(f"{base_url}/orders{query}")
        self.wait_page_ready("order-list")
        return self

    def total(self):
        return int(self.find(self.by_page("order-list")).get_attribute("data-total"))

    def open_detail(self, order_id):
        self.click_testid(f"order_detail_btn_{order_id}")
        self.wait_present(
            (By.CSS_SELECTOR, '[data-testid="order_detail_drawer"][data-state="ready"]')
        )
        return self

    def wait_detail_contains(self, text, timeout=None):
        locator = self.by_testid("order_detail_items_table")
        return self.wait_until(lambda d: text in d.find_element(*locator).text, timeout)

    def refund_visible(self, order_id):
        return self.is_displayed(self.by_testid(f"order_refund_btn_{order_id}"))

    def has_any_refund_button(self):
        return self.count((By.CSS_SELECTOR, '[data-testid^="order_refund_btn_"]')) > 0


