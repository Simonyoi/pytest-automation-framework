"""数据看板"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class DashboardPage(BasePage):
    def open(self, base_url):
        self.driver.get(f"{base_url}/dashboard")
        self.wait_page_ready("dashboard")
        return self

    def card(self, testid):
        return self.wait_visible(self.by_testid(testid))

    def low_stock_table(self):
        return self.wait_visible(self.by_testid("dashboard_low_stock_table"))

    def generated_at(self):
        return self.text_testid("dashboard_generated_at")
