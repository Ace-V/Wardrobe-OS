"""Domain exceptions and centralized FastAPI exception handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application exception rendered using the standard API error envelope."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource was not found.", code: str = "NOT_FOUND") -> None:
        super().__init__(message, code=code, status_code=404)


class ConflictError(AppError):
    def __init__(
        self, message: str = "Resource conflict.", code: str = "DUPLICATE_RESOURCE"
    ) -> None:
        super().__init__(message, code=code, status_code=409)


class BadRequestError(AppError):
    def __init__(self, message: str = "Invalid request.", code: str = "BAD_REQUEST") -> None:
        super().__init__(message, code=code, status_code=400)


class UnauthorizedError(AppError):
    def __init__(
        self, message: str = "Authentication is required.", code: str = "UNAUTHORIZED"
    ) -> None:
        super().__init__(message, code=code, status_code=401)


class RateLimitError(AppError):
    def __init__(self, message: str, code: str = "RATE_LIMITED") -> None:
        super().__init__(message, code=code, status_code=429)


class DatabaseUnavailableError(AppError):
    def __init__(self, message: str = "Database is currently unavailable.") -> None:
        super().__init__(message, code="DATABASE_UNAVAILABLE", status_code=503)


class PayloadTooLargeError(AppError):
    def __init__(
        self,
        message: str = "Uploaded file exceeds maximum allowed size.",
        code: str = "FILE_TOO_LARGE",
    ) -> None:
        super().__init__(message, code=code, status_code=413)


class UnsupportedMediaTypeError(AppError):
    def __init__(
        self, message: str = "Unsupported media type.", code: str = "UNSUPPORTED_MEDIA_TYPE"
    ) -> None:
        super().__init__(message, code=code, status_code=415)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "request_id": request_id_ctx.get("-"),
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers matching API_DESIGN.md."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("Application error: %s", exc.message, extra={"code": exc.code})
        else:
            logger.info("Client error: %s", exc.message, extra={"code": exc.code})
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        return _error_response(422, "VALIDATION_ERROR", "Request validation failed.", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            413: "FILE_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
        }
        code = code_map.get(exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return _error_response(exc.status_code, code, message)

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("Unhandled database error", exc_info=exc)
        return _error_response(500, "DATABASE_ERROR", "A database error occurred.")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error", exc_info=exc)
        return _error_response(500, "INTERNAL_ERROR", "An unexpected server error occurred.")
