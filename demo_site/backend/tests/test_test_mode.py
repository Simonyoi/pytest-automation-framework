"""TEST_MODE, fixed accounts and the fixed dataset contract."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.database import Base, make_engine, make_session_factory
from app.models import User, UserRole, UserStatus
from app.security import access_token_ttl_seconds, hash_password
from app.seed import parse_seed_now, seed_database

from .conftest import auth_headers, login

APP_TZ = timezone(timedelta(hours=8))


def make_client(**overrides) -> TestClient:
    tmp = tempfile.mkdtemp()
    base = dict(
        database_url=f"sqlite:///{tmp}/test.sqlite3",
        upload_dir=f"{tmp}/uploads",
        secret_key="test-secret-key-for-pytest-0123456789",
        auto_seed=False,
        environment="test",
        enable_test_api=True,
        test_token="tok",
        seed_now="2026-01-01T12:00:00+08:00",
    )
    base.update(overrides)
    settings = Settings(**base)
    return TestClient(create_app(settings=settings), raise_server_exceptions=False)


def reset(client: TestClient) -> dict:
    response = client.post("/api/v1/_test/reset", headers={"X-Test-Token": "tok"})
    assert response.status_code == 200, response.text
    return response.json()["data"]


# ---------------------------------------------------------------------------
# Fixed accounts
# ---------------------------------------------------------------------------
def test_fixed_accounts_can_login_and_disabled_is_403():
    with make_client() as client:
        reset(client)
        for email, password, expected_role in [
            ("admin@test.com", "Admin@123", "ADMIN"),
            ("operator@test.com", "Operator@123", "OPERATOR"),
            ("viewer@test.com", "Viewer@123", "VIEWER"),
        ]:
            data = login(client, email, password)
            assert data["user"]["role"] == expected_role
            assert data["user"]["email"] == email

        disabled = client.post(
            "/api/v1/auth/login",
            json={"email": "disabled@test.com", "password": "Disabled@123"},
        )
        assert disabled.status_code == 403
        assert disabled.json()["message"] == "账号已被禁用，请联系管理员"


# ---------------------------------------------------------------------------
# Fixed dataset shape
# ---------------------------------------------------------------------------
def test_fixed_dataset_shape_and_purpose():
    with make_client() as client:
        summary = reset(client)
        assert (summary["users"], summary["categories"]) == (4, 3)
        assert (summary["products"], summary["orders"], summary["coupons"]) == (10, 5, 2)

        admin = auth_headers(login(client, "admin@test.com", "Admin@123")["access_token"])

        products = client.get("/api/v1/products?page_size=100", headers=admin).json()["data"]
        items = products["items"]
        assert products["total"] == 10
        assert sum(1 for p in items if p["status"] == "OFF_SALE") == 1
        assert sum(1 for p in items if p["stock"] == 0) == 1
        stock_zero = next(p for p in items if p["stock"] == 0)
        assert stock_zero["sku"] == "PHONE-002"

        orders = client.get("/api/v1/orders?page_size=100", headers=admin).json()["data"]["items"]
        assert {o["status"] for o in orders} == {
            "PENDING_PAID",
            "PAID",
            "SHIPPED",
            "COMPLETED",
            "REFUNDED",
        }
        referenced_ids = {item["product_id"] for order in orders for item in order["items"]}
        assert referenced_ids  # at least one product is referenced by an order

        coupons = client.get("/api/v1/coupons?page_size=100", headers=admin).json()["data"]["items"]
        by_code = {c["code"]: c for c in coupons}
        assert set(by_code) == {"VALID100", "EXPIRED100"}
        assert by_code["VALID100"]["usable"] is True
        assert by_code["EXPIRED100"]["is_expired"] is True
        assert by_code["EXPIRED100"]["usable"] is False


def test_seed_is_idempotent_and_force_is_reproducible():
    with make_client() as client:
        first = reset(client)
        assert first["seeded"] is True

        # A plain re-seed (without force) is a no-op and writes nothing.
        with client.app.state.session_factory() as db:
            second = seed_database(db, now=parse_seed_now("2026-01-01T12:00:00+08:00"))
        assert second["seeded"] is False
        assert second["users"] == 4

        admin = auth_headers(login(client, "admin@test.com", "Admin@123")["access_token"])
        before = client.get("/api/v1/orders?sort_order=asc", headers=admin).json()["data"]["items"]

        third = client.post("/api/v1/_test/reset", headers={"X-Test-Token": "tok"})
        assert third.status_code == 200
        after = client.get("/api/v1/orders?sort_order=asc", headers=admin).json()["data"]["items"]

        assert [o["order_no"] for o in before] == [o["order_no"] for o in after]
        assert [o["created_at"] for o in before] == [o["created_at"] for o in after]


# ---------------------------------------------------------------------------
# TEST_MODE
# ---------------------------------------------------------------------------
def test_test_mode_shortens_access_token_to_60_seconds():
    with make_client(test_mode=True) as client:
        reset(client)
        data = login(client, "admin@test.com", "Admin@123")
        assert data["expires_in"] == 60

        payload = jwt.decode(
            data["access_token"],
            "test-secret-key-for-pytest-0123456789",
            algorithms=["HS256"],
        )
        assert payload["exp"] - payload["iat"] == 60

        me = client.get("/api/v1/auth/me", headers=auth_headers(data["access_token"]))
        assert me.status_code == 200


def test_test_mode_accepts_only_fixed_verification_code():
    with make_client(test_mode=True) as client:
        reset(client)
        ok = client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@test.com",
                "password": "Admin@123",
                "code": "123456",
            },
        )
        assert ok.status_code == 200

        bad = client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@test.com",
                "password": "Admin@123",
                "code": "000000",
            },
        )
        assert bad.status_code == 422
        assert bad.json()["message"] == "验证码错误"

        # No captcha is required in this build, so omitting the field still works.
        omitted = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@test.com", "password": "Admin@123"},
        )
        assert omitted.status_code == 200


def test_test_mode_never_applies_in_production():
    production = Settings(
        environment="production",
        test_mode=True,
        access_token_minutes=30,
    )
    assert production.test_mode_active is False
    assert access_token_ttl_seconds(production) == 30 * 60

    # The fixed verification code is ignored outside TEST_MODE as well.
    with make_client(test_mode=False) as client:
        reset(client)
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@test.com",
                "password": "Admin@123",
                "code": "000000",
            },
        )
        assert response.status_code == 200
        assert response.json()["data"]["expires_in"] == 30 * 60


def test_test_mode_requires_test_api_flag_to_reset():
    with make_client(test_mode=True, enable_test_api=False) as client:
        response = client.post("/api/v1/_test/reset", headers={"X-Test-Token": "tok"})
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Dataset consistency guard
# ---------------------------------------------------------------------------
def test_health_reports_dataset_status():
    with make_client() as client:
        assert client.get("/api/v1/health").json()["data"]["dataset"] == "empty"
        reset(client)
        assert client.get("/api/v1/health").json()["data"]["dataset"] == "fixed"


def test_legacy_database_is_reported_as_legacy(tmp_path):
    database_url = f"sqlite:///{(tmp_path / 'legacy.sqlite3').as_posix()}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as db:
        db.add(
            User(
                email="admin@example.com",
                password_hash=hash_password("Admin12345"),
                nickname="旧账号",
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
            )
        )
        db.commit()
    engine.dispose()

    settings = Settings(
        database_url=database_url,
        upload_dir=str(tmp_path / "uploads"),
        secret_key="test-secret-key-for-pytest-0123456789",
        auto_seed=False,
        environment="test",
    )
    app = create_app(settings=settings)
    assert app.state.dataset_status == "legacy"
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["data"]["dataset"] == "legacy"
