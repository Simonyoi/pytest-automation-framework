"""Additive SQLite migrations.

The project intentionally keeps ``Base.metadata.create_all`` as the schema source
of truth (no Alembic).  When a column / constraint changes, ``create_all`` will
not touch an existing table, so the few additive migrations we need live here.

Every step is idempotent and safe to run on every startup.
"""

from __future__ import annotations

import logging

from sqlalchemy import Engine

from .database import Base

logger = logging.getLogger("ecommerce_admin.migrations")

_IDEMPOTENCY_CONSTRAINT = "uq_idempotency_user_endpoint_key"


def _columns(conn, table: str) -> set[str]:
    rows = conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def _table_sql(conn, table: str) -> str:
    row = conn.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).first()
    return row[0] if row else ""


def migrate_schema(engine: Engine) -> list[str]:
    """Apply pending additive migrations and return what was applied."""
    if not str(engine.url).startswith("sqlite"):
        Base.metadata.create_all(engine)
        return []

    applied: list[str] = []
    with engine.begin() as conn:
        tables = {
            row[0]
            for row in conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        if "users" in tables and "token_version" not in _columns(conn, "users"):
            conn.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0"
            )
            applied.append("users.token_version")

        if "orders" in tables and "refund_reason" not in _columns(conn, "orders"):
            conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN refund_reason VARCHAR(200)")
            applied.append("orders.refund_reason")

        if "idempotency_records" in tables:
            if _IDEMPOTENCY_CONSTRAINT not in _table_sql(conn, "idempotency_records"):
                # Only transient replay guards live here, so rebuilding is cheap
                # and avoids SQLite's limited ALTER TABLE support.
                conn.exec_driver_sql("DROP TABLE idempotency_records")
                applied.append(
                    "idempotency_records rebuilt (unique scope = user + endpoint + key)"
                )

    # Recreate any table we just dropped with the current model definition.
    Base.metadata.create_all(engine)

    for item in applied:
        logger.info("schema migration applied: %s", item)
    return applied
