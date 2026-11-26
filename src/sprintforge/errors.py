from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AppError(Exception):
    status: int
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.message


class ValidationError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(422, "validation_error", message, details or {})


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication is required"):
        super().__init__(401, "unauthorized", message)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission for this action"):
        super().__init__(403, "forbidden", message)


class NotFoundError(AppError):
    def __init__(self, resource: str):
        super().__init__(404, "not_found", f"{resource} was not found")


class ConflictError(AppError):
    def __init__(self, message: str):
        super().__init__(409, "conflict", message)

