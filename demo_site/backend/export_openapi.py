"""Export the FastAPI OpenAPI schema to docs/openapi.json.

Usage (from backend/):
    python export_openapi.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

# Keep the export side-effect free: do not touch the developer database.
os.environ["AUTO_SEED"] = "false"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["UPLOAD_DIR"] = str(Path(__file__).resolve().parent / "uploads")

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    settings = Settings(
        database_url="sqlite://",
        upload_dir=str(Path(__file__).resolve().parent / "uploads"),
        auto_seed=False,
    )
    app = create_app(settings=settings)
    schema = app.openapi()
    target = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"OpenAPI schema written to {target}")
    print(f"paths: {len(schema.get('paths', {}))}")


if __name__ == "__main__":
    main()
