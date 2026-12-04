import allure
from selenium.webdriver.common.by import By

from pages.user_page import UserPage


@allure.feature("Web UI-用户")
class TestUsers:

    @allure.story("全选与行复选框锚点")
    def test_checkboxes(self, admin_driver, web_base_url):
        page = UserPage(admin_driver).open(web_base_url)
        page.check(page.select_all_checkbox())
        assert page.row_checkbox(2).is_selected() is True

    @allure.story("启停确认框可取消且不改变状态")
    def test_cancel_toggle(self, admin_driver, web_base_url):
        page = UserPage(admin_driver).open(web_base_url)
        page.cancel_toggle(2)
        assert "启用" in page.cell_text("user_table", 2, "status")
