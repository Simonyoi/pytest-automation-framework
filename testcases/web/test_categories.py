import allure
from selenium.webdriver.common.by import By

from pages.category_page import CategoryPage


@allure.feature("Web UI-分类")
class TestCategories:

    @allure.story("分类表格与新增入口")
    def test_admin_view(self, admin_driver, web_base_url):
        page = CategoryPage(admin_driver).open(web_base_url)
        assert page.rows() == 3
        assert page.has_add_button() is True

    @allure.story("VIEWER 无新增/删除入口")
    def test_viewer_readonly(self, viewer_driver, web_base_url):
        page = CategoryPage(viewer_driver).open(web_base_url)
        assert page.has_add_button() is False
        assert page.count((By.CSS_SELECTOR, '[data-testid^="category_delete_btn_"]')) == 0
