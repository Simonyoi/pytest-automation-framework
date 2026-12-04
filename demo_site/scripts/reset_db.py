"""Drop and recreate every table in the configured database.

Usage (from the repository root):

    python scripts/reset_db.py
    python scripts/reset_db.py --database-url sqlite:///./tmp/test.sqlite3

This removes all rows AND all tables, then rebuilds the schema from the
SQLAlchemy models. It does not seed anything — use ``seed.py`` or
``reset_and_seed.py`` for that.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.database import Base, make_engine  # noqa: E402


def reset_database(database_url: str | None = None) -> str:
    settings = get_settings()
    if database_url:
        settings = settings.model_copy(update={"database_url": database_url})

    engine = make_engine(settings.database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    engine.dispose()
    return settings.database_url


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset the database schema")
    parser.add_argument("--database-url", default=None, help="override DATABASE_URL")
    args = parser.parse_args()

    url = reset_database(args.database_url)
    print(f"database reset: {url}")


if __name__ == "__main__":
    main()
