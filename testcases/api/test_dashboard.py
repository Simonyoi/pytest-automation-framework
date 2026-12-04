from datetime import datetime, timedelta, timezone

import allure
import pytest

from common.base_api import BaseApi

APP_TZ = timezone(timedelta(hours=8))


@allure.feature("接口-看板")
class TestDashboard:

    @allure.story("汇总数字与固定数据集一致")
    @pytest.mark.smoke
    def test_summary(self, dashboard_api, order_api):
        data = BaseApi.data(dashboard_api.summary())
        assert data["total_products"] == 10
        assert data["low_stock_threshold"] == 10
        assert data["low_stock_count"] == 5
        assert len(data["low_stock_products"]) == 5
        assert data["generated_at"].endswith("+00:00")

        today = datetime.now(APP_TZ).date()
        orders = BaseApi.data(order_api.list(page_size=100))["items"]
        expected_today = sum(
            1
            for order in orders
            if datetime.fromisoformat(order["created_at"]).astimezone(APP_TZ).date() == today
        )
        assert data["today_order_count"] == expected_today
