"""Reset the schema and seed the fixed dataset in one command.

Usage (from the repository root):

    python scripts/reset_and_seed.py
    python scripts/reset_and_seed.py --database-url sqlite:///./tmp/e2e.sqlite3
    python scripts/reset_and_seed.py --now 2026-06-01T12:00:00+08:00

Result: an empty database rebuilt from the models and filled with exactly
4 users / 3 categories / 10 products / 5 orders / 2 coupons.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from reset_db import reset_database  # noqa: E402
from seed import DEFAULT_CLOCK, seed  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset + seed the fixed test dataset")
    parser.add_argument("--database-url", default=None, help="override DATABASE_URL")
    parser.add_argument("--now", default=None, help=f"seed clock (default {DEFAULT_CLOCK})")
    args = parser.parse_args()

    url = reset_database(args.database_url)
    summary = seed(args.database_url, args.now, force=True)
    summary["reset"] = True
    summary["database_url"] = url
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
