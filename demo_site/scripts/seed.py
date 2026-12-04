"""Seed the fixed test dataset.

The dataset is fully specified in ``backend/app/seed.py``:

    4 users, 3 categories, 10 products, 5 orders, 2 coupons

Usage (from the repository root):

    python scripts/seed.py
    python scripts/seed.py --now 2026-01-01T12:00:00+08:00
    python scripts/seed.py --force           # wipe rows first, then re-seed

Idempotency: running it twice on a non-empty database is a no-op (the second
run returns ``seeded: false`` and writes nothing). ``--force`` makes it
reproducible instead of a no-op: all rows are deleted, then re-created.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.database import Base, make_engine, make_session_factory  # noqa: E402
from app.seed import parse_seed_now, seed_database  # noqa: E402

# Pinned by default so two runs produce byte-identical rows (order numbers,
# created_at, coupon expiry). Override with --now or SEED_NOW.
DEFAULT_CLOCK = "2026-01-01T12:00:00+08:00"


def seed(database_url: str | None = None, now: str | None = None, force: bool = False) -> dict:
    settings = get_settings()
    updates: dict[str, object] = {}
    if database_url:
        updates["database_url"] = database_url
    if updates:
        settings = settings.model_copy(update=updates)

    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    pinned = parse_seed_now(now or os.environ.get("SEED_NOW") or DEFAULT_CLOCK)
    with session_factory() as db:
        summary = seed_database(db, settings.upload_dir, now=pinned, force=force)
    engine.dispose()
    summary["database_url"] = settings.database_url
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the fixed test dataset")
    parser.add_argument("--database-url", default=None, help="override DATABASE_URL")
    parser.add_argument("--now", default=None, help=f"seed clock (default {DEFAULT_CLOCK})")
    parser.add_argument("--force", action="store_true", help="delete rows and re-seed")
    args = parser.parse_args()

    summary = seed(args.database_url, args.now, args.force)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
