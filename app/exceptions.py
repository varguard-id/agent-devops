from datetime import datetime

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette import status

from app.config import Settings, get_settings
from app.schemas.common import ApiErrorResponse, ErrorDetail


class AppError(Exception):
    def __init__(
        self,
        *,
        message: str,
        code: str,
        status_code: int,
        action: str | None = None,
        detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.action = action
        self.detail = detail


def build_timestamp(settings: Settings | None = None) -> datetime:
    resolved = settings or get_settings()
    return datetime.now(tz=resolved.timezone)


def build_error_response(
    *,
    message: str,
    code: str,
    status_code: int,
    action: str | None = None,
    detail: str | None = None,
) -> JSONResponse:
    payload = ApiErrorResponse(
        action=action,
        message=message,
        error=ErrorDetail(code=code, detail=detail),
        timestamp=build_timestamp(),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return build_error_response(
        message=exc.message,
        code=exc.code,
        status_code=exc.status_code,
        action=exc.action,
        detail=exc.detail,
    )


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first_error = errors[0] if errors else None
    detail = None
    if first_error:
        location = ".".join(str(part) for part in first_error.get("loc", []))
        detail = f"{location}: {first_error.get('msg')}"
    return build_error_response(
        message="Invalid request parameters",
        code="INVALID_PARAMETER",
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=detail,
    )


async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return build_error_response(
        message="Internal server error",
        code="INTERNAL_ERROR",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
