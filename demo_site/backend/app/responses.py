from dataclasses import dataclass
from typing import Any

from fastapi import Query

from . import messages


def success(data: Any = None, message: str = messages.OK) -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data}


def page_data(items: list[Any], total: int, page: int, page_size: int) -> dict[str, Any]:
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination_params(
    page: int = Query(default=1, ge=1, le=1_000_000),
    page_size: int = Query(default=10, ge=1, le=100),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)
