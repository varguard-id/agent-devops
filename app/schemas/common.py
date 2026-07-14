from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    detail: str | None = None


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    action: str
    message: str
    data: T
    timestamp: datetime

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "action": "get_host_summary",
                "message": "Host summary retrieved",
                "data": {},
                "timestamp": "2026-07-14T14:00:00+07:00",
            }
        }
    )


class ApiErrorResponse(BaseModel):
    success: bool = False
    action: str | None = None
    message: str
    error: ErrorDetail
    timestamp: datetime

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "action": "get_container",
                "message": "Container not found",
                "error": {
                    "code": "CONTAINER_NOT_FOUND",
                    "detail": "Container backend-api was not found",
                },
                "timestamp": "2026-07-14T14:00:00+07:00",
            }
        }
    )


class ToolDefinition(BaseModel):
    name: str
    description: str
    method: str
    path: str
    risk: str


class ToolsResponse(BaseModel):
    tools: list[ToolDefinition] = Field(default_factory=list)
