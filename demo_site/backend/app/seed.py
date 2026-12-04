from __future__ import annotations

import argparse
import struct
import zlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import Base, make_engine, make_session_factory
from .models import (
    Category,
    Coupon,
    CouponType,
    IdempotencyRecord,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    ProductStatus,
    TokenBlacklist,
    User,
    UserRole,
    UserStatus,
)
from .security import hash_password
from .timeutils import APP_TZ, to_naive_utc, utcnow

# Fixed test dataset. Every number here is asserted by backend tests and the
# Playwright suite, so changing it means updating docs/test-data.md as well.

SEED_PALETTE = [
    ("#e0f2fe", "手机"),
    ("#fef3c7", "数码"),
    ("#dcfce7", "家居"),
    ("#fce7f3", "服饰"),
    ("#ede9fe", "好物"),
    ("#ffedd5", "精选"),
]

# password -> plaintext, documented in README / docs/test-data.md
TEST_ACCOUNTS = [
    ("admin@test.com", "Admin@123", "超级管理员", UserRole.ADMIN, UserStatus.ACTIVE),
    ("operator@test.com", "Operator@123", "运营专员", UserRole.OPERATOR, UserStatus.ACTIVE),
    ("viewer@test.com", "Viewer@123", "只读访客", UserRole.VIEWER, UserStatus.ACTIVE),
    ("disabled@test.com", "Disabled@123", "已禁用成员", UserRole.MEMBER, UserStatus.DISABLED),
]

CATEGORY_SPECS = [
    ("数码电子", None, 1),
    ("家居生活", None, 2),
    ("服饰箱包", None, 3),
]

# (name, sku, category, price, stock, status, image index)
PRODUCT_SPECS = [
    ("星耀手机 Pro", "PHONE-001", "数码电子", 399900, 20, ProductStatus.ON_SALE, 1),
    ("星耀手机 Lite", "PHONE-002", "数码电子", 219900, 0, ProductStatus.ON_SALE, 1),
    ("轻薄商务笔记本", "LAPTOP-001", "数码电子", 629900, 8, ProductStatus.ON_SALE, 2),
    ("无线降噪耳机", "AUDIO-001", "数码电子", 89900, 3, ProductStatus.ON_SALE, 2),
    ("智能运动手表", "WEAR-001", "数码电子", 129900, 15, ProductStatus.ON_SALE, 5),
    ("便携胶囊咖啡机", "HOME-001", "家居生活", 45900, 6, ProductStatus.ON_SALE, 3),
    ("不粘炒锅 30cm", "KITCHEN-001", "家居生活", 19900, 30, ProductStatus.ON_SALE, 3),
    ("亚麻休闲衬衫", "FASHION-001", "服饰箱包", 25900, 12, ProductStatus.ON_SALE, 4),
    ("轻量运动跑鞋", "FASHION-002", "服饰箱包", 45900, 9, ProductStatus.ON_SALE, 4),
    ("城市通勤双肩包", "FASHION-003", "服饰箱包", 29900, 5, ProductStatus.OFF_SALE, 6),
]

# Coupon validity is evaluated against the real clock, so the fixtures use
# absolute anchors instead of offsets: VALID100 is usable until 2099 and
# EXPIRED100 has always been expired. This keeps the matrix stable no matter
# what SEED_NOW is pinned to.
COUPON_SPECS = [
    (
        "VALID100",
        CouponType.FULL_REDUCTION,
        10000,
        1000,
        datetime(2099, 12, 31, 23, 59, 59, tzinfo=APP_TZ),
        True,
    ),
    (
        "EXPIRED100",
        CouponType.FULL_REDUCTION,
        10000,
        1000,
        datetime(2020, 1, 1, 0, 0, 0, tzinfo=APP_TZ),
        True,
    ),
]

# (customer email, [(product index, quantity)], status, hours before seed clock)
ORDER_SPECS = [
    ("viewer@test.com", [(0, 1)], OrderStatus.PENDING_PAID, 1),
    ("admin@test.com", [(3, 1)], OrderStatus.PAID, 2),
    ("viewer@test.com", [(7, 2)], OrderStatus.SHIPPED, 3),
    ("admin@test.com", [(2, 1)], OrderStatus.COMPLETED, 4),
    ("viewer@test.com", [(5, 1)], OrderStatus.REFUNDED, 5),
]


def parse_seed_now(value: str | None) -> datetime:
    """Resolve ``SEED_NOW`` to a naive UTC datetime (defaults to real now)."""
    if not value:
        return utcnow()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:  # pragma: no cover - configuration error
        raise ValueError(f"SEED_NOW must be ISO-8601, got {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


def _png_bytes(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """Minimal solid-colour PNG so seeded images are valid uploaded formats."""
    row = b"\x00" + bytes(rgb) * width
    raw = row * height

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _write_seed_images(upload_dir: str | None = None) -> None:
    from pathlib import Path

    path = Path(upload_dir or get_settings().upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    for index, (bg, _label) in enumerate(SEED_PALETTE, start=1):
        (path / f"seed-{index}.png").write_bytes(_png_bytes(320, 320, _hex_to_rgb(bg)))


def _truncate(db: Session) -> None:
    """Delete every row in FK-safe order so a forced re-seed starts from zero."""
    for model in (
        IdempotencyRecord,
        TokenBlacklist,
        OrderItem,
        Order,
        Product,
        Category,
        Coupon,
        User,
    ):
        db.execute(delete(model))
    db.flush()


def dataset_summary() -> dict:
    """The shape of the fixed dataset, without touching the database."""
    return {
        "users": len(TEST_ACCOUNTS),
        "categories": len(CATEGORY_SPECS),
        "products": len(PRODUCT_SPECS),
        "orders": len(ORDER_SPECS),
        "coupons": len(COUPON_SPECS),
    }


def seed_database(
    db: Session,
    upload_dir: str | None = None,
    *,
    now: datetime | None = None,
    force: bool = False,
) -> dict:
    """Idempotent fixed-dataset seed. Returns a summary dictionary.

    ``now`` pins every generated timestamp so repeated runs (with the same
    clock) are identical. Running it twice on a non-empty database is a no-op
    unless ``force=True``.
    """
    now = now or utcnow()
    existing_users = int(db.scalar(select(func.count()).select_from(User)) or 0)
    if existing_users > 0:
        if not force:
            return {
                "seeded": False,
                "reason": "database already contains users",
                "users": existing_users,
            }
        _truncate(db)

    _write_seed_images(upload_dir)

    users: dict[str, User] = {}
    for index, (email, password, nickname, role, status) in enumerate(TEST_ACCOUNTS):
        user = User(
            email=email,
            password_hash=hash_password(password),
            nickname=nickname,
            role=role,
            status=status,
            token_version=0,
            created_at=now - timedelta(days=60) + timedelta(minutes=index),
        )
        db.add(user)
        users[email] = user
    db.flush()

    categories: dict[str, Category] = {}
    for name, parent_name, sort in CATEGORY_SPECS:
        parent_id = categories[parent_name].id if parent_name else None
        category = Category(name=name, parent_id=parent_id, sort=sort)
        db.add(category)
        db.flush()
        categories[name] = category

    products: list[Product] = []
    for index, (name, sku, category_name, price, stock, status, image_index) in enumerate(
        PRODUCT_SPECS
    ):
        product = Product(
            name=name,
            sku=sku,
            category_id=categories[category_name].id,
            price=price,
            stock=stock,
            status=status,
            image_url=f"/uploads/seed-{image_index}.png",
            description=f"{name}，固定测试数据。",
            created_at=now - timedelta(days=30) + timedelta(minutes=index),
            updated_at=now - timedelta(days=30) + timedelta(minutes=index),
        )
        db.add(product)
        products.append(product)
    db.flush()

    for index, (code, coupon_type, threshold, value, expire_at, enabled) in enumerate(
        COUPON_SPECS
    ):
        db.add(
            Coupon(
                code=code,
                type=coupon_type,
                threshold=threshold,
                value=value,
                expire_at=to_naive_utc(expire_at),
                enabled=enabled,
                created_at=now - timedelta(days=10) + timedelta(minutes=index),
            )
        )

    for index, (email, lines, status, hours_ago) in enumerate(ORDER_SPECS, start=1):
        created_at = now - timedelta(hours=hours_ago)
        total = sum(products[product_index].price * quantity for product_index, quantity in lines)
        order = Order(
            order_no=f"SEED{created_at:%Y%m%d%H%M%S}{index:03d}",
            user_id=users[email].id,
            total_amount=total,
            status=status,
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(order)
        db.flush()
        for product_index, quantity in lines:
            product = products[product_index]
            # Historical orders are seeded without deducting stock so the fixed
            # product inventory is exactly what PRODUCT_SPECS declares.
            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=product.price,
                )
            )

    db.commit()
    summary = dataset_summary()
    summary["seeded"] = True
    summary["generated_at"] = now.isoformat()
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the fixed test dataset")
    parser.add_argument("--reset", action="store_true", help="drop and recreate all tables first")
    parser.add_argument(
        "--now",
        default=None,
        help="pin the seed clock (ISO-8601); defaults to SEED_NOW or the current time",
    )
    args = parser.parse_args()

    settings = get_settings()
    engine = make_engine(settings.database_url)
    if args.reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    pinned = parse_seed_now(args.now or settings.seed_now)
    with session_factory() as db:
        summary = seed_database(db, now=pinned, force=args.reset)
    print(summary)


if __name__ == "__main__":
    main()
