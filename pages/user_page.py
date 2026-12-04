"""用户管理（仅 ADMIN）"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class UserPage(BasePage):
    def open(self, base_url):
        self.driver.get(f"{base_url}/users")
        self.wait_page_ready("user-list")
        return self

    def select_all_checkbox(self):
        """原生 input 被 label 遮住，直接 click 会点到 label。"""
        return self.wait_present(self.by_testid("user_select_all_checkbox"))

    def row_checkbox(self, user_id):
        return self.wait_present(self.by_testid(f"user_row_checkbox_{user_id}"))

    def check(self, element):
        self.driver.execute_script("arguments[0].click();", element)

    def cancel_toggle(self, user_id):
        trigger = f"user_toggle_status_btn_{user_id}"
        self.click_testid(trigger)
        cancel = f"user_toggle_status_cancel_btn_{user_id}"
        self.click_testid(cancel)
        self.wait_until(
            lambda d: not d.find_elements(
                By.CSS_SELECTOR, f'[data-testid="{cancel}"]'
            ) or not d.find_element(By.CSS_SELECTOR, f'[data-testid="{cancel}"]').is_displayed()
        )
