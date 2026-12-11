"""Friendly, structured errors. Raw stack traces are never returned to the app."""
from __future__ import annotations

from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(self, status_code: int, code: str, message: str, retryable: bool = False):
        super().__init__(status_code=status_code, detail={"code": code, "message": message, "retryable": retryable})


def not_found(what: str = "Resource") -> AppError:
    return AppError(404, "not_found", f"{what} not found.")


def forbidden(message: str = "You do not have permission to do that.") -> AppError:
    return AppError(403, "forbidden", message)


def bad_request(message: str, code: str = "invalid_request") -> AppError:
    return AppError(400, code, message)


class ProviderError(Exception):
    """Raised by AI provider adapters. `retryable` hints the client to offer Retry."""

    def __init__(self, provider: str, message: str, retryable: bool = True):
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.retryable = retryable


class ProviderNotConfigured(ProviderError):
    def __init__(self, provider: str, message: str):
        super().__init__(provider, message, retryable=False)
