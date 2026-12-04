from functools import lru_cache
from pathlib import Path

from fastapi import Request
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment / backend/.env."""

    app_name: str = "电商运营管理后台 API"
    environment: str = "development"
    api_prefix: str = "/api/v1"

    secret_key: str = "change-me-in-production-9f4c2a7e8b1d6350"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    database_url: str = f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}"
    upload_dir: str = str(BASE_DIR / "uploads")
    max_upload_size: int = 2 * 1024 * 1024
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    auto_seed: bool = True

    # Deterministic fixtures -------------------------------------------------
    # When SEED_NOW is set (ISO-8601), the seed generates absolutely stable
    # timestamps / order numbers so tests can assert exact values.
    seed_now: str | None = None
    # Test-only endpoints are mounted only when BOTH flags are set.
    enable_test_api: bool = False
    test_token: str = "local-test-token"

    # Contract / behaviour knobs --------------------------------------------
    low_stock_threshold: int = 10
    idempotency_ttl_hours: int = 24
    docs_enabled: bool = True

    # Test-only switches (never honoured when ENVIRONMENT=production) --------
    test_mode: bool = False
    fixed_verification_code: str = "123456"
    test_access_token_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def test_mode_active(self) -> bool:
        """TEST_MODE is hard-disabled in production, no matter what env says."""
        return bool(self.test_mode) and self.environment.strip().lower() != "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_app_settings(request: Request) -> Settings:
    """Return the settings bound to this app instance (supports TestClient overrides)."""
    return request.app.state.settings
