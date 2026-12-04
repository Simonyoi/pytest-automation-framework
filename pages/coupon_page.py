"""优惠券列表"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class CouponPage(BasePage):
    def open(self, base_url):
        self.driver.get(f"{base_url}/coupons")
        self.wait_page_ready("coupon-list")
        return self

    def expired_badges(self):
        return self.count((By.CSS_SELECTOR, '[data-testid="coupon_table"] [data-expired="true"]'))

    def table_text(self):
        return self.text_testid("coupon_table")
