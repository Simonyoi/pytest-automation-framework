from typing import Any


class ApiError(Exception):
    """Domain error rendered by the global exception handler."""

    def __init__(self, status_code: int, message: str, data: Any = None) -> None:
        self.status_code = status_code
        self.message = message
        self.data = data
        super().__init__(message)
