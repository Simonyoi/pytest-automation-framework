import allure
import pytest

from common.base_api import BaseApi


@allure.feature("接口-用户")
class TestUsers:

    @allure.story("ADMIN 分页列表与总数")
    @pytest.mark.smoke
    def test_list(self, user_api):
        data = BaseApi.data(user_api.list(page=1, page_size=10))
        assert data["total"] == 4
        assert set(data) == {"items", "total", "page", "page_size"}
        emails = {item["email"] for item in data["items"]}
        assert emails == {"admin@test.com", "operator@test.com", "viewer@test.com", "disabled@test.com"}

    @allure.story("按角色筛选")
    def test_filter_role(self, user_api):
        data = BaseApi.data(user_api.list(role="ADMIN"))
        assert data["total"] == 1
        assert data["items"][0]["email"] == "admin@test.com"

    @allure.story("分页越界返回空 items")
    def test_pagination_overflow(self, user_api):
        data = BaseApi.data(user_api.list(page=999))
        assert data["items"] == []
        assert data["total"] == 4

    @allure.story("用户不存在返回 404")
    def test_not_found(self, user_api):
        BaseApi.error(user_api.detail(999999), 404, "用户不存在")

    @allure.story("重复邮箱返回 409")
    def test_duplicate_email(self, user_api):
        resp = user_api.create(
            {
                "email": "admin@test.com",
                "password": "Another123",
                "nickname": "重复邮箱",
                "role": "MEMBER",
                "status": "ACTIVE",
            }
        )
        BaseApi.error(resp, 409, "该邮箱已被注册")

    @allure.story("ADMIN 不能禁用自己")
    def test_self_disable(self, user_api):
        resp = user_api.update_status(1, "DISABLED")
        BaseApi.error(resp, 409, "不能禁用或降级自己的账号")

    @allure.story("批量禁用空数组返回 422")
    def test_batch_empty(self, user_api):
        resp = user_api.batch_disable([])
        BaseApi.error(resp, 422)

    @allure.story("OPERATOR 与 VIEWER 访问用户管理返回 403")
    def test_only_admin(self, operator_client, viewer_client):
        BaseApi.error(operator_client.get("/users"), 403, "无权限执行此操作")
        BaseApi.error(viewer_client.get("/users"), 403, "无权限执行此操作")
        BaseApi.error(operator_client.post("/users", json={}), 403)
