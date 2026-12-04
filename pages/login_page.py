"""登录页"""
from selenium.webdriver.common.by import By

from common.base_page import BasePage


class LoginPage(BasePage):
    EMAIL = (By.CSS_SELECTOR, '[data-testid="login_email_input"]')
    PASSWORD = (By.CSS_SELECTOR, '[data-testid="login_password_input"]')
    SUBMIT = (By.CSS_SELECTOR, '[data-testid="login_submit_btn"]')
    TITLE = (By.CSS_SELECTOR, '[data-page="login"]')

    def open(self, base_url):
        self.driver.get(f"{base_url}/login")
        self.wait_visible(self.TITLE)
        return self

    def login(self, email, password):
        self.input(self.EMAIL, email)
        self.input(self.PASSWORD, password)
        self.click(self.SUBMIT)
        return self

    def wait_dashboard(self):
        self.wait_page_ready("dashboard")
