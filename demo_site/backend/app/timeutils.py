"""Single source of truth for time handling.

Storage format: **naive UTC** (SQLite ``DateTime`` columns have no tz support).

API format: ISO-8601 **with an explicit UTC offset** so clients never have to
guess.  Business day boundaries ("today") are always computed in ``APP_TZ``
(UTC+8) and converted to UTC for querying, which keeps the dashboard and the
order date filter on the exact same calendar.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

APP_TZ = timezone(timedelta(hours=8))
UTC = timezone.utc


def utcnow() -> datetime:
    """Current time as naive UTC, ready for a SQLite DateTime column."""
    return datetime.now(UTC).replace(tzinfo=None)


def ensure_utc(value: datetime) -> datetime:
    """Attach UTC to naive values (stored as UTC) and convert aware values."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def to_naive_utc(value: datetime) -> datetime:
    """Normalise any datetime to the storage format."""
    return ensure_utc(value).replace(tzinfo=None)


def api_datetime(value: datetime | None) -> str | None:
    """Serialize for the API: always timezone-aware, never ambiguous."""
    if value is None:
        return None
    return ensure_utc(value).isoformat()


def day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    """``[start, end)`` in UTC for a UTC+8 natural day."""
    start_local = datetime.combine(day, time.min, tzinfo=APP_TZ)
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(UTC).replace(tzinfo=None),
        end_local.astimezone(UTC).replace(tzinfo=None),
    )


def today_bounds_utc() -> tuple[datetime, datetime]:
    """``[start, end)`` in UTC for *today* in UTC+8."""
    return day_bounds_utc(datetime.now(APP_TZ).date())


def now_app_tz() -> datetime:
    return datetime.now(APP_TZ)


def end_of_day_utc(value: datetime) -> datetime:
    """Last instant of the UTC+8 calendar day that ``value`` falls on.

    Coupons stay usable through the whole expiry day (23:59:59.999999 UTC+8);
    the boundary instant itself is inclusive.
    """
    local_date = ensure_utc(value).astimezone(APP_TZ).date()
    end_local = datetime.combine(local_date, time(23, 59, 59, 999999), tzinfo=APP_TZ)
    return end_local.astimezone(UTC).replace(tzinfo=None)
