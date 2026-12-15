"""
Exception Hierarchy & Handlers.
"""
from typing import Any, Dict
import logging
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.observability.context import current_ids


class AppException(Exception):
    """Base exception untuk aplikasi."""
    def __init__(self, message: str, status_code: int = 400, code: str = "internal_error",
                 details: Dict[str, Any] = None):
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}
        super().__init__(message)


class ValidationError(AppException):
    def __init__(self, message: str, field: str = None, details: Dict[str, Any] = None):
        super().__init__(
            message=message, status_code=422, code="validation_error",
            details={"field": field, **(details or {})},
        )


class NotFoundError(AppException):
    def __init__(self, resource: str, identifier: str):
        super().__init__(
            message=f"{resource} dengan identifier '{identifier}' tidak ditemukan",
            status_code=404, code="not_found",
            details={"resource": resource, "identifier": identifier},
        )


class NotAuthorizedError(AppException):
    def __init__(self, message: str = "Tidak memiliki akses"):
        super().__init__(message=message, status_code=403, code="auth_failed")


class ConflictError(AppException):
    def __init__(self, message: str, details: Dict[str, Any] = None):
        super().__init__(message=message, status_code=409, code="conflict", details=details)


class InternalError(AppException):
    def __init__(self, message: str = "Terjadi kesalahan internal"):
        super().__init__(message=message, status_code=500, code="internal_error")


class ProviderUnavailableError(AppException):
    def __init__(self, provider: str):
        super().__init__(
            message=f"Provider '{provider}' tidak tersedia",
            status_code=503, code="dependency_unavailable",
            details={"provider": provider},
        )


def _error_envelope(exc: AppException, request_id: str) -> Dict[str, Any]:
    return {
        "error": {
            "code": exc.code,
            "message": exc.message,
            "request_id": request_id,
            "details": exc.details,
        }
    }


def register_exception_handlers(app):
    """Register exception handlers (§4 envelope error + request_id)."""
    from app.exceptions import (
        AppException, ValidationError, NotFoundError,
        NotAuthorizedError, ConflictError, InternalError, ProviderUnavailableError,
    )

    def _envelope_response(exc: AppException, status_code: int, request: Request):
        ids = current_ids()
        rid = ids.get("request_id", "-")
        return JSONResponse(
            status_code=status_code,
            content=_error_envelope(exc, rid),
        )

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(ValidationError)
    async def validation_exception_handler(request: Request, exc: ValidationError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(NotFoundError)
    async def not_found_exception_handler(request: Request, exc: NotFoundError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(NotAuthorizedError)
    async def auth_exception_handler(request: Request, exc: NotAuthorizedError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(ConflictError)
    async def conflict_exception_handler(request: Request, exc: ConflictError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(InternalError)
    async def internal_exception_handler(request: Request, exc: InternalError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(ProviderUnavailableError)
    async def provider_exception_handler(request: Request, exc: ProviderUnavailableError):
        return _envelope_response(exc, exc.status_code, request)

    @app.exception_handler(RequestValidationError)
    async def validation_request_handler(request: Request, exc: RequestValidationError):
        ids = current_ids()
        rid = ids.get("request_id", "-")
        errors = []
        for err in exc.errors():
            errors.append({
                "type": err.get("type", "value_error"),
                "loc": err.get("loc", []),
                "msg": err.get("msg", ""),
            })
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Validasi permintaan gagal",
                    "request_id": rid,
                    "details": {"errors": errors},
                }
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logging.getLogger(__name__).exception(
            "Unhandled exception: %s %s",
            request.method,
            request.url.path,
        )
        ids = current_ids()
        rid = ids.get("request_id", "-")
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Terjadi kesalahan tidak diketahui",
                    "request_id": rid,
                    "details": {},
                }
            },
        )


def internal_error(operation: str, exc: Exception) -> HTTPException:
    """S-09: log full detail server-side, return a generic client 500.

    Keeps the existing {"detail": ...} HTTPException shape so frontend error
    handling is unchanged, but never interpolates the raw exception text.
    """
    logging.getLogger(__name__).error("%s failed", operation, exc_info=exc)
    return HTTPException(
        status_code=500,
        detail="Terjadi kesalahan internal layanan. Coba lagi atau hubungi operator.",
    )

