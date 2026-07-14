from fastapi import Depends
from fastapi.security import APIKeyHeader
from starlette import status

from app.config import Settings, get_settings
from app.exceptions import AppError


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_app_settings() -> Settings:
    return get_settings()


async def verify_api_key(
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_app_settings),
) -> None:
    if api_key != settings.devops_api_key:
        raise AppError(
            message="Invalid API key",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
