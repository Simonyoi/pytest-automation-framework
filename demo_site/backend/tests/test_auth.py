from .conftest import auth_headers, login


def test_login_success_envelope(ctx):
    response = ctx.client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.com", "password": "Admin12345"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 0
    assert payload["message"] == "登录成功"
    assert payload["data"]["token_type"] == "bearer"
    assert payload["data"]["expires_in"] == 1800
    assert payload["data"]["user"]["role"] == "ADMIN"
    assert payload["data"]["access_token"]
    assert payload["data"]["refresh_token"]


def test_login_wrong_password_and_disabled_account(ctx):
    wrong = ctx.client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.com", "password": "WrongPass123"},
    )
    assert wrong.status_code == 401
    assert wrong.json() == {"code": 401, "message": "邮箱或密码错误", "data": None}

    disabled = ctx.client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@test.com", "password": "Disabled12345"},
    )
    assert disabled.status_code == 403
    assert disabled.json()["message"] == "账号已被禁用，请联系管理员"


def test_register_validation_duplicate_and_default_role(ctx):
    weak = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "new@test.com", "password": "abcdefgh", "nickname": "新用户"},
    )
    assert weak.status_code == 422
    assert weak.json()["code"] == 422

    bad_email = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "NewUser123", "nickname": "新用户"},
    )
    assert bad_email.status_code == 422

    duplicate = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "admin@test.com", "password": "NewUser123", "nickname": "新用户"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["message"] == "该邮箱已被注册"

    created = ctx.client.post(
        "/api/v1/auth/register",
        json={"email": "new@test.com", "password": "NewUser123", "nickname": "新用户"},
    )
    assert created.status_code == 201
    assert created.json()["data"]["user"]["role"] == "VIEWER"


def test_refresh_rotation_and_logout_revocation(ctx):
    tokens = login(ctx.client, "admin@test.com", "Admin12345")
    old_refresh = tokens["refresh_token"]
    old_access = tokens["access_token"]

    refreshed = ctx.client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()["data"]
    assert new_tokens["refresh_token"] != old_refresh

    replay = ctx.client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401

    me = ctx.client.get("/api/v1/auth/me", headers=auth_headers(new_tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "admin@test.com"

    logged_out = ctx.client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(old_access),
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logged_out.status_code == 200
    revoked = ctx.client.get("/api/v1/auth/me", headers=auth_headers(old_access))
    assert revoked.status_code == 401
    assert revoked.json()["code"] == 401


def test_unauthenticated_and_unknown_route_are_unified(ctx):
    unauthorized = ctx.client.get("/api/v1/products")
    assert unauthorized.status_code == 401
    assert set(unauthorized.json().keys()) == {"code", "message", "data"}

    not_found = ctx.client.get("/api/v1/does-not-exist")
    assert not_found.status_code == 404
    assert not_found.json()["code"] == 404
    assert not_found.json()["message"] == "资源不存在"
