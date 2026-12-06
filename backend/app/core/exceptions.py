"""Application exceptions and FastAPI standard error envelope handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Structured domain or HTTP error rendered via the standard error envelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str | None]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


class NotFoundError(AppError):
    """Resource not found (404)."""

    def __init__(self, message: str, details: list[dict[str, str | None]] | None = None) -> None:
        super().__init__(status_code=404, code="NOT_FOUND", message=message, details=details)


class ConflictError(AppError):
    """Conflict with current resource state (409)."""

    def __init__(
        self,
        message: str,
        code: str = "CONFLICT",
        details: list[dict[str, str | None]] | None = None,
    ) -> None:
        super().__init__(status_code=409, code=code, message=message, details=details)


class ValidationDomainError(AppError):
    """Semantic or input validation failure (422)."""

    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        details: list[dict[str, str | None]] | None = None,
    ) -> None:
        super().__init__(status_code=422, code=code, message=message, details=details)


class BadRequestError(AppError):
    """Malformed request (400)."""

    def __init__(
        self,
        message: str,
        code: str = "BAD_REQUEST",
        details: list[dict[str, str | None]] | None = None,
    ) -> None:
        super().__init__(status_code=400, code=code, message=message, details=details)


class PayloadTooLargeError(AppError):
    """Uploaded payload exceeds allowed size limit (413)."""

    def __init__(self, message: str, details: list[dict[str, str | None]] | None = None) -> None:
        super().__init__(
            status_code=413, code="PAYLOAD_TOO_LARGE", message=message, details=details
        )


class UnsupportedMediaError(AppError):
    """Unsupported file extension or media type (415)."""

    def __init__(self, message: str, details: list[dict[str, str | None]] | None = None) -> None:
        super().__init__(
            status_code=415, code="UNSUPPORTED_FILE_TYPE", message=message, details=details
        )


def build_error_payload(
    *,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build standard API error envelope dict."""
    cleaned_details: list[dict[str, str]] = []
    for item in details or []:
        entry: dict[str, str] = {"reason": str(item.get("reason", "Invalid value"))}
        field = item.get("field")
        if field is not None:
            entry["field"] = str(field)
        cleaned_details.append(entry)
    return {
        "error": {
            "code": code,
            "message": message,
            "details": cleaned_details,
        }
    }


def _format_loc(loc: tuple[Any, ...] | list[Any]) -> str | None:
    parts = [str(part) for part in loc if part not in ("body", "query", "path")]
    return ".".join(parts) if parts else None


def register_exception_handlers(app: FastAPI) -> None:
    """Register unified JSON error handlers on a FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=exc.code,
                message=exc.message,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details: list[dict[str, Any]] = []
        for err in exc.errors():
            details.append(
                {
                    "field": _format_loc(err.get("loc", ())),
                    "reason": err.get("msg", "Validation error"),
                }
            )
        first_msg = details[0]["reason"] if details else "Request validation failed."
        return JSONResponse(
            status_code=422,
            content=build_error_payload(
                code="VALIDATION_ERROR",
                message=first_msg,
                details=details,
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "error" in detail:
            return JSONResponse(status_code=exc.status_code, content=detail)
        message = str(detail) if detail else "HTTP request error"
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=message,
                details=[],
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal server error occurred.",
                details=[{"reason": type(exc).__name__}],
            ),
        )
