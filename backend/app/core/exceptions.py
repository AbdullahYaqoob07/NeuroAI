"""Domain exception hierarchy and global FastAPI error handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base structured domain error serialized into the standard API error envelope."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class BadRequestError(AppError):
    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="BAD_REQUEST",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(
            message,
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions.") -> None:
        super().__init__(
            message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ConflictError(AppError):
    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class UnprocessableError(AppError):
    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(
            message,
            code="UNPROCESSABLE_ENTITY",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )


class RateLimitError(AppError):
    def __init__(
        self,
        message: str = "Too many requests. Please try again later.",
        *,
        retry_after_seconds: int | None = None,
    ) -> None:
        details = (
            {"retryAfterSeconds": retry_after_seconds}
            if retry_after_seconds is not None
            else None
        )
        super().__init__(
            message,
            code="RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=details,
        )
        self.retry_after_seconds = retry_after_seconds


class ExternalServiceError(AppError):
    def __init__(self, message: str = "Upstream service unavailable.") -> None:
        super().__init__(
            message,
            code="EXTERNAL_SERVICE_ERROR",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


def _error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "requestId": request_id_ctx.get(),
        }
    }


def _extract_pg_sqlstate(exc: IntegrityError) -> str | None:
    orig = getattr(exc, "orig", None)
    if orig is None:
        return None
    sqlstate = getattr(orig, "sqlstate", None)
    if isinstance(sqlstate, str):
        return sqlstate
    inner = getattr(orig, "__cause__", None)
    inner_state = getattr(inner, "sqlstate", None)
    return inner_state if isinstance(inner_state, str) else None


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers that never leak internal stack traces."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        headers: dict[str, str] = {}
        if isinstance(exc, RateLimitError) and exc.retry_after_seconds is not None:
            headers["Retry-After"] = str(exc.retry_after_seconds)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload(
                "VALIDATION_ERROR",
                "Request validation failed.",
                sanitized_errors,
            ),
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(
        _request: Request, exc: IntegrityError
    ) -> JSONResponse:
        sqlstate = _extract_pg_sqlstate(exc)
        logger.warning(
            "Database integrity conflict handled",
            extra={"sqlstate": sqlstate, "request_id": request_id_ctx.get()},
        )

        if sqlstate == "23505":
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    "CONFLICT",
                    "A record with these unique attributes already exists.",
                ),
            )
        if sqlstate == "23P01":
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    "POSITION_CONFLICT",
                    "Ordering position conflicts with an existing active item.",
                ),
            )
        if sqlstate in {"23001", "23503"}:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    "REFERENCE_CONFLICT",
                    "Operation violates a relational dependency or referenced record does not exist.",
                ),
            )
        if sqlstate == "23514":
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content=_error_payload(
                    "CONSTRAINT_VIOLATION",
                    "Submitted values violate a domain integrity constraint.",
                ),
            )

        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_payload(
                "DATABASE_CONFLICT",
                "Database integrity constraint prevented the operation.",
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(
        _request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.exception(
            "Unhandled database error",
            extra={"request_id": request_id_ctx.get(), "exc_type": type(exc).__name__},
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                "DATABASE_UNAVAILABLE",
                "Database service is temporarily unavailable.",
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled internal error",
            extra={"request_id": request_id_ctx.get(), "exc_type": type(exc).__name__},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "INTERNAL_SERVER_ERROR",
                "An unexpected error occurred.",
            ),
        )
