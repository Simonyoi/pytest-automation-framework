import allure

from pages.coupon_page import CouponPage


@allure.feature("Web UI-优惠券")
class TestCoupons:

    @allure.story("已过期券显示红色标签")
    def test_expired_badge(self, admin_driver, web_base_url):
        page = CouponPage(admin_driver).open(web_base_url)
        text = page.table_text()
        assert "VALID100" in text
        assert "EXPIRED100" in text
        assert page.expired_badges() == 1
