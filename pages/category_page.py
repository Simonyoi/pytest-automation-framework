"""分类管理"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class CategoryPage(BasePage):
    def open(self, base_url):
        self.driver.get(f"{base_url}/categories")
        self.wait_page_ready("category-list")
        return self

    def rows(self):
        return self.count((By.CSS_SELECTOR, '[data-testid="category_table"] tr[data-row-key]'))

    def has_add_button(self):
        return self.is_displayed(self.by_testid("category_add_btn"))
