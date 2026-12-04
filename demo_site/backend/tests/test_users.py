from .conftest import auth_headers, login


def admin_headers(ctx):
    return auth_headers(login(ctx.client, "admin@test.com", "Admin12345")["access_token"])


def test_user_list_pagination_filters_and_overflow(ctx):
    headers = admin_headers(ctx)
    first = ctx.client.get("/api/v1/users?page=1&page_size=2", headers=headers)
    assert first.status_code == 200
    payload = first.json()["data"]
    assert payload["total"] == 4
    assert len(payload["items"]) == 2
    assert payload["page"] == 1
    assert payload["page_size"] == 2

    overflow = ctx.client.get("/api/v1/users?page=999&page_size=10", headers=headers)
    assert overflow.status_code == 200
    assert overflow.json()["data"]["items"] == []
    assert overflow.json()["data"]["total"] == 4

    filtered = ctx.client.get("/api/v1/users?role=OPERATOR", headers=headers)
    assert filtered.status_code == 200
    assert [user["role"] for user in filtered.json()["data"]["items"]] == ["OPERATOR"]

    active = ctx.client.get("/api/v1/users?status=ACTIVE&sort_by=email&sort_order=asc", headers=headers)
    assert active.status_code == 200
    emails = [user["email"] for user in active.json()["data"]["items"]]
    assert emails == sorted(emails)

    bad_sort = ctx.client.get("/api/v1/users?sort_by=password_hash", headers=headers)
    assert bad_sort.status_code == 422


def test_user_search_rejects_sql_injection_and_long_input(ctx):
    headers = admin_headers(ctx)
    injection = ctx.client.get("/api/v1/users", params={"q": "' OR 1=1 --"}, headers=headers)
    assert injection.status_code == 422

    too_long = ctx.client.get("/api/v1/users", params={"q": "a" * 101}, headers=headers)
    assert too_long.status_code == 422


def test_user_crud_idempotency_and_duplicate_email(ctx):
    headers = admin_headers(ctx)
    idem = {"Idempotency-Key": "user-create-key-0001"}
    body = {
        "email": "created@test.com",
        "password": "Created123",
        "nickname": "新成员",
        "role": "OPERATOR",
        "status": "ACTIVE",
    }
    created = ctx.client.post("/api/v1/users", json=body, headers={**headers, **idem})
    assert created.status_code == 201
    assert created.json()["data"]["role"] == "OPERATOR"

    duplicate_submit = ctx.client.post("/api/v1/users", json=body, headers={**headers, **idem})
    assert duplicate_submit.status_code == 409
    assert duplicate_submit.json()["message"] == "请勿重复提交"

    duplicate_email = ctx.client.post(
        "/api/v1/users",
        json={**body, "email": "admin@test.com"},
        headers={**headers, "Idempotency-Key": "user-create-key-0002"},
    )
    assert duplicate_email.status_code == 409
    assert duplicate_email.json()["message"] == "该邮箱已被注册"


def test_user_status_reset_password_batch_disable(ctx):
    headers = admin_headers(ctx)
    operator_id = ctx.user_ids["operator"]
    viewer_id = ctx.user_ids["viewer"]

    self_disable = ctx.client.patch(
        f"/api/v1/users/{ctx.user_ids['admin']}/status",
        json={"status": "DISABLED"},
        headers=headers,
    )
    assert self_disable.status_code == 409

    reset = ctx.client.post(
        f"/api/v1/users/{operator_id}/reset-password",
        json={"new_password": "NewPass123"},
        headers=headers,
    )
    assert reset.status_code == 200
    assert reset.json()["message"] == "密码重置成功"
    relogin = login(ctx.client, "operator@test.com", "NewPass123")
    assert relogin["user"]["id"] == operator_id

    disabled = ctx.client.patch(
        f"/api/v1/users/{viewer_id}/status",
        json={"status": "DISABLED"},
        headers=headers,
    )
    assert disabled.status_code == 200
    blocked = ctx.client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@test.com", "password": "Viewer12345"},
    )
    assert blocked.status_code == 403

    batch = ctx.client.post(
        "/api/v1/users/batch-disable",
        json={"ids": [operator_id]},
        headers={**headers, "Idempotency-Key": "batch-disable-key-0001"},
    )
    assert batch.status_code == 200
    assert batch.json()["data"]["disabled_count"] == 1


def test_only_admin_can_manage_users(ctx):
    operator_token = login(ctx.client, "operator@test.com", "Operator12345")["access_token"]
    viewer_token = login(ctx.client, "viewer@test.com", "Viewer12345")["access_token"]
    assert ctx.client.get("/api/v1/users", headers=auth_headers(operator_token)).status_code == 403
    assert ctx.client.get("/api/v1/users", headers=auth_headers(viewer_token)).status_code == 403
    assert (
        ctx.client.post(
            "/api/v1/users",
            json={
                "email": "x@test.com",
                "password": "Xxx123456",
                "nickname": "x",
                "role": "VIEWER",
                "status": "ACTIVE",
            },
            headers=auth_headers(viewer_token),
        ).status_code
        == 403
    )
