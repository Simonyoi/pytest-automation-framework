from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import (
    Category,
    Coupon,
    CouponType,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    ProductStatus,
    User,
    UserRole,
    UserStatus,
)
from app.security import hash_password


@dataclass
class TestContext:
    client: TestClient
    app: FastAPI
    user_ids: dict[str, int]
    product_ids: dict[str, int]
    category_ids: dict[str, int]
    order_ids: list[int]
    coupon_id: int


def _create_user(db, email: str, nickname: str, role: UserRole, status: UserStatus, password: str):
    user = User(
        email=email,
        password_hash=hash_password(password),
        nickname=nickname,
        role=role,
        status=status,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def ctx(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.sqlite3').as_posix()}",
        upload_dir=str(tmp_path / "uploads"),
        secret_key="test-secret-key-for-pytest-0123456789",
        auto_seed=False,
        access_token_minutes=30,
        refresh_token_days=7,
    )
    app = create_app(settings=settings)
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    with app.state.session_factory() as db:
        admin = _create_user(
            db, "admin@test.com", "测试管理员", UserRole.ADMIN, UserStatus.ACTIVE, "Admin12345"
        )
        operator = _create_user(
            db,
            "operator@test.com",
            "测试运营",
            UserRole.OPERATOR,
            UserStatus.ACTIVE,
            "Operator12345",
        )
        viewer = _create_user(
            db, "viewer@test.com", "测试只读", UserRole.VIEWER, UserStatus.ACTIVE, "Viewer12345"
        )
        _create_user(
            db,
            "disabled@test.com",
            "已禁用",
            UserRole.VIEWER,
            UserStatus.DISABLED,
            "Disabled12345",
        )

        root = Category(name="数码", parent_id=None, sort=1)
        db.add(root)
        db.flush()
        phone = Category(name="手机", parent_id=root.id, sort=1)
        db.add(phone)
        db.flush()

        product1 = Product(
            name="测试手机",
            sku="TEST-001",
            category_id=phone.id,
            price=10000,
            stock=10,
            status=ProductStatus.ON_SALE,
        )
        product2 = Product(
            name="低库存耳机",
            sku="TEST-002",
            category_id=phone.id,
            price=5000,
            stock=3,
            status=ProductStatus.ON_SALE,
        )
        product3 = Product(
            name="零库存商品",
            sku="TEST-003",
            category_id=phone.id,
            price=3000,
            stock=0,
            status=ProductStatus.ON_SALE,
        )
        product4 = Product(
            name="未被引用商品",
            sku="TEST-004",
            category_id=phone.id,
            price=8000,
            stock=50,
            status=ProductStatus.ON_SALE,
        )
        db.add_all([product1, product2, product3, product4])
        db.flush()

        order1 = Order(
            order_no="TESTORDER001",
            user_id=viewer.id,
            total_amount=10000,
            status=OrderStatus.PAID,
            created_at=now,
            updated_at=now,
        )
        order2 = Order(
            order_no="TESTORDER002",
            user_id=viewer.id,
            total_amount=20000,
            status=OrderStatus.COMPLETED,
            created_at=now,
            updated_at=now,
        )
        db.add_all([order1, order2])
        db.flush()
        db.add_all(
            [
                OrderItem(
                    order_id=order1.id,
                    product_id=product1.id,
                    quantity=1,
                    unit_price=product1.price,
                ),
                OrderItem(
                    order_id=order2.id,
                    product_id=product1.id,
                    quantity=2,
                    unit_price=product1.price,
                ),
            ]
        )
        coupon = Coupon(
            code="SAVE10",
            type=CouponType.FULL_REDUCTION,
            threshold=10000,
            value=1000,
            expire_at=now + timedelta(days=30),
            enabled=True,
        )
        db.add(coupon)
        db.commit()

        user_ids = {
            "admin": admin.id,
            "operator": operator.id,
            "viewer": viewer.id,
        }
        product_ids = {
            "phone": product1.id,
            "headphones": product2.id,
            "zero": product3.id,
            "unused": product4.id,
        }
        category_ids = {"root": root.id, "phone": phone.id}
        order_ids = [order1.id, order2.id]
        coupon_id = coupon.id

    with TestClient(app) as client:
        yield TestContext(
            client=client,
            app=app,
            user_ids=user_ids,
            product_ids=product_ids,
            category_ids=category_ids,
            order_ids=order_ids,
            coupon_id=coupon_id,
        )
    app.state.engine.dispose()


def login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["data"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
