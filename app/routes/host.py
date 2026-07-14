from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.exceptions import build_timestamp
from app.schemas.common import ApiResponse
from app.schemas.host import HostMetrics, HostProcessesResponse, HostSummary
from app.security import get_app_settings, verify_api_key
from app.services.host_service import HostService


router = APIRouter(prefix="/api/v1/host", tags=["host"], dependencies=[Depends(verify_api_key)])


async def get_host_service(settings=Depends(get_app_settings)) -> HostService:
    return HostService(settings=settings)


@router.get(
    "/summary",
    summary="Get host summary",
    description="Get basic hostname, OS, kernel, uptime, boot time, and CPU core information for the local host.",
    operation_id="get_host_summary",
    response_model=ApiResponse[HostSummary],
)
async def get_host_summary(host_service: HostService = Depends(get_host_service)) -> ApiResponse[HostSummary]:
    data = host_service.get_summary()
    return ApiResponse(
        action="get_host_summary",
        message="Host summary retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/metrics",
    summary="Get host metrics",
    description="Get CPU, memory, swap, disk, and load average metrics for the local host.",
    operation_id="get_host_metrics",
    response_model=ApiResponse[HostMetrics],
)
async def get_host_metrics(host_service: HostService = Depends(get_host_service)) -> ApiResponse[HostMetrics]:
    data = host_service.get_metrics()
    return ApiResponse(
        action="get_host_metrics",
        message="Host metrics retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/processes",
    summary="Get top host processes",
    description="List top host processes sorted by CPU or memory usage.",
    operation_id="get_host_processes",
    response_model=ApiResponse[HostProcessesResponse],
)
async def get_host_processes(
    host_service: HostService = Depends(get_host_service),
    sort_by: Annotated[Literal["cpu", "memory"], Query(description="Sort processes by CPU or memory usage")] = "cpu",
    limit: Annotated[int, Query(ge=1, le=50, description="Maximum number of processes to return")] = 10,
) -> ApiResponse[HostProcessesResponse]:
    data = host_service.get_processes(sort_by=sort_by, limit=limit)
    return ApiResponse(
        action="get_host_processes",
        message="Host processes retrieved",
        data=data,
        timestamp=build_timestamp(),
    )
