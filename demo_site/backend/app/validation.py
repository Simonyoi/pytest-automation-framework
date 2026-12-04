import re

from . import messages
from .errors import ApiError

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Quote / statement delimiters used by the vast majority of SQL injection payloads.
DANGEROUS_CHARS_RE = re.compile(r"[\"'`;<>]")
SQLI_PATTERNS_RE = re.compile(
    r"(\bunion\s+select\b|\bselect\b[\s\S]{0,80}\bfrom\b|\binsert\s+into\b|"
    r"\bdelete\s+from\b|\bupdate\b[\s\S]{0,80}\bset\b|\bdrop\s+table\b|"
    r"\balter\s+table\b|--|/\*|\*/|\\x27|\\x22|%27|%22)",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SKU_RE = re.compile(r"^[A-Za-z0-9_-]{3,50}$")
COUPON_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
ORDER_NO_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def validate_safe_text(value: str, label: str, *, max_length: int, min_length: int = 1) -> str:
    """Strip and reject control characters / SQL-injection looking input."""
    cleaned = value.strip()
    if len(cleaned) < min_length:
        raise ValueError(f"{label}长度不能少于 {min_length} 个字符")
    if len(cleaned) > max_length:
        raise ValueError(f"{label}长度不能超过 {max_length} 个字符")
    if CONTROL_CHARS_RE.search(cleaned):
        raise ValueError(f"{label}包含非法控制字符")
    if DANGEROUS_CHARS_RE.search(cleaned):
        raise ValueError(f"{label}包含非法特殊字符")
    if SQLI_PATTERNS_RE.search(cleaned):
        raise ValueError(f"{label}包含疑似 SQL 注入内容")
    return cleaned


def ensure_safe_search(value: str | None, label: str = "搜索关键词") -> str | None:
    if value is None or value == "":
        return None
    if len(value) > 100:
        raise ApiError(422, f"{label}长度不能超过 100 个字符")
    if CONTROL_CHARS_RE.search(value):
        raise ApiError(422, f"{label}包含非法控制字符")
    if DANGEROUS_CHARS_RE.search(value) or SQLI_PATTERNS_RE.search(value):
        raise ApiError(422, f"{label}包含非法字符")
    return value.strip() or None


def validate_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("密码长度至少 8 位")
    if len(value) > 64:
        raise ValueError("密码长度不能超过 64 位")
    if not re.search(r"[A-Za-z]", value):
        raise ValueError("密码必须包含字母")
    if not re.search(r"\d", value):
        raise ValueError("密码必须包含数字")
    if CONTROL_CHARS_RE.search(value):
        raise ValueError("密码包含非法控制字符")
    return value
