import allure
import pytest

from common.base_api import BaseApi
from common.read_data import get_test_data

CASES = get_test_data("api/auth_data.yaml")["login_cases"]
PARAMS = [
    pytest.param(case, id=case["name"], marks=pytest.mark.smoke)
    if case.get("smoke") else pytest.param(case, id=case["name"])
    for case in CASES
]


@allure.feature("接口-认证")
class TestAuth:

    @allure.story("登录（成功与失败矩阵）")
    @pytest.mark.parametrize("case", PARAMS)
    def test_login(self, auth_api, case):
        resp = auth_api.login(case["email"], case["password"])
        if case["expect_status"] == 200:
            _, data = BaseApi.envelope(resp)
            assert data["user"]["role"] == case["expect_role"]
            assert data["user"]["email"] == case["email"]
            assert data["token_type"] == "bearer"
            assert data["expires_in"] > 0
            assert data["access_token"] and data["refresh_token"]
        else:
            body = BaseApi.error(resp, case["expect_status"], case.get("expect_msg"))
            field = case.get("expect_field")
            if field:
                locs = {item["loc"] for item in body["data"]["errors"]}
                assert field in locs, f"缺少字段级错误 {field}: {locs}"

    @allure.story("刷新令牌轮换：旧 refresh 立即失效")
    def test_refresh_rotation(self, auth_api, accounts):
        login = auth_api.login(accounts["viewer"]["email"], accounts["viewer"]["password"])
        data = BaseApi.data(login)

        refreshed = auth_api.refresh(data["refresh_token"])
        new_data = BaseApi.data(refreshed)
        assert new_data["access_token"] != data["access_token"]
        assert new_data["refresh_token"] != data["refresh_token"]

        replay = auth_api.refresh(data["refresh_token"])
        BaseApi.error(replay, 401)

    @allure.story("登出后 access token 立即失效")
    def test_logout_revokes_token(self, auth_api, api_base_url, api_timeout, accounts):
        data = BaseApi.data(auth_api.login(accounts["operator"]["email"], accounts["operator"]["password"]))
        me = auth_api.me()
        assert me.status_code == 401  # auth_api 没有 token，先确认未认证

        from api.auth_api import AuthApi

        authed = AuthApi(api_base_url, timeout=api_timeout, token=data["access_token"])
        try:
            assert authed.me().status_code == 200
            assert authed.logout(data["refresh_token"]).status_code == 200
            assert authed.me().status_code == 401
        finally:
            authed.close()

    @allure.story("重复邮箱注册返回 409")
    def test_register_duplicate_email(self, auth_api):
        resp = auth_api.register("admin@test.com", "Another123", "重复注册")
        BaseApi.error(resp, 409)

    @allure.story("当前用户信息")
    def test_me_roles(self, api_base_url, api_timeout, tokens):
        from api.auth_api import AuthApi

        for role, expected in (("admin", "ADMIN"), ("operator", "OPERATOR"), ("viewer", "VIEWER")):
            client = AuthApi(api_base_url, timeout=api_timeout, token=tokens[role]["access_token"])
            try:
                data = BaseApi.data(client.me())
                assert data["role"] == expected
            finally:
                client.close()


