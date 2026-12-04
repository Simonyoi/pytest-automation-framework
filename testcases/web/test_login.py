import allure
import pytest
from selenium.webdriver.common.by import By

from common.base_api import BaseApi
from common.read_data import get_test_data
from pages.login_page import LoginPage

CASES = get_test_data("web/login_data.yaml")["login_cases"]
PARAMS = [
    pytest.param(case, id=case["name"], marks=pytest.mark.smoke)
    if case.get("smoke") else pytest.param(case, id=case["name"])
    for case in CASES
]


@allure.feature("Web UI-登录")
class TestLogin:

    @allure.story("登录矩阵")
    @pytest.mark.parametrize("case", PARAMS)
    def test_login(self, driver, web_base_url, case):
        page = LoginPage(driver).open(web_base_url)
        page.login(case["email"], case["password"])

        if case["expect"] == "success":
            page.wait_page_ready("dashboard")
            assert "/dashboard" in driver.current_url
            assert "管理员" in page.text_testid("layout_user_role")
        elif case["expect"] == "error":
            page.wait_toast("error", case["expect_msg"])
            assert "/login" in driver.current_url
        else:
            alerts = driver.find_elements(By.CSS_SELECTOR, 'form [role="alert"]')
            assert alerts, "表单校验未出现行内错误"
            assert "/login" in driver.current_url

    @allure.story("未登录访问受保护页跳登录")
    def test_redirect_when_anonymous(self, driver, web_base_url):
        driver.get(f"{web_base_url}/orders")
        LoginPage(driver).wait_visible(LoginPage.TITLE)
        assert "/login" in driver.current_url
        assert "redirect" in driver.current_url
