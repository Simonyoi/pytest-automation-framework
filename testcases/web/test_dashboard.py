import allure
import pytest

from pages.dashboard_page import DashboardPage


@allure.feature("Web UI-看板")
class TestDashboard:

    @allure.story("看板就绪与指标卡")
    @pytest.mark.smoke
    def test_dashboard(self, admin_driver, web_base_url):
        page = DashboardPage(admin_driver).open(web_base_url)
        for testid in (
            "dashboard_today_orders",
            "dashboard_today_gmv",
            "dashboard_total_products",
            "dashboard_low_stock",
        ):
            assert page.card(testid).is_displayed()

        assert "无线降噪耳机" in page.low_stock_table().text
        assert page.generated_at()
