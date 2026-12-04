import allure

from common.base_api import BaseApi


@allure.feature("接口-契约")
class TestContract:

    @allure.story("GET 接口统一返回 code=0 且带 message/data")
    def test_envelope_on_reads(self, admin_client):
        for path in (
            "/auth/me",
            "/users",
            "/products",
            "/categories",
            "/orders",
            "/coupons",
            "/dashboard/summary",
        ):
            message, data = BaseApi.envelope(admin_client.get(path))
            assert isinstance(message, str) and message
            assert data is not None

    @allure.story("分页字段固定为 items/total/page/page_size")
    def test_pagination_keys(self, admin_client):
        data = BaseApi.data(admin_client.get("/products", params={"page": 1, "page_size": 10}))
        assert set(data) == {"items", "total", "page", "page_size"}

    @allure.story("422 带 data.errors")
    def test_422_shape(self, admin_client):
        resp = admin_client.get(
            "/orders", params={"start_date": "2026-12-31", "end_date": "2026-01-01"}
        )
        body = BaseApi.error(resp, 422, "开始日期不能晚于结束日期")
        assert body["data"]["errors"][0]["type"] == "business_rule"

    @allure.story("未知路由 404 / 方法不允许 405 仍是统一信封")
    def test_404_405(self, admin_client):
        BaseApi.error(admin_client.get("/nope"), 404, "资源不存在")
        BaseApi.error(admin_client.patch("/health", json={}), 405, "请求方法不允许")

    @allure.story("响应头带 X-Request-Id")
    def test_request_id(self, admin_client):
        assert admin_client.get("/health").headers.get("X-Request-Id")
