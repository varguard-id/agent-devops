from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Path, Query

from app.exceptions import build_timestamp
from app.routes.health import get_docker_service
from app.schemas.common import ApiResponse
from app.schemas.docker import (
    ContainerActionRequest,
    ContainerActionResponse,
    ContainerDetail,
    ContainerListResponse,
    ContainerLogsResponse,
    ContainerStatsResponse,
    DockerImagesResponse,
    DockerInfoSummary,
    DockerUsageResponse,
    StopRestartRequest,
)
from app.security import get_app_settings, verify_api_key
from app.services.docker_service import DockerService


CONTAINER_ID_PATTERN = r"^[a-zA-Z0-9_.-]+$"

router = APIRouter(prefix="/api/v1/docker", tags=["docker"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/info",
    summary="Get Docker information",
    description="Get a compact summary of the Docker daemon, container counts, image count, CPU count, and total memory.",
    operation_id="get_docker_info",
    response_model=ApiResponse[DockerInfoSummary],
)
async def get_docker_info(
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[DockerInfoSummary]:
    data = docker_service.get_info()
    return ApiResponse(
        action="get_docker_info",
        message="Docker info retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/containers",
    summary="List Docker containers",
    description="List Docker containers filtered by status and optional name.",
    operation_id="list_docker_containers",
    response_model=ApiResponse[ContainerListResponse],
)
async def list_docker_containers(
    docker_service: DockerService = Depends(get_docker_service),
    status: Annotated[
        Literal["all", "running", "stopped", "paused", "restarting"],
        Query(description="Filter containers by status"),
    ] = "all",
    name: Annotated[str | None, Query(description="Optional case-insensitive container name filter")] = None,
) -> ApiResponse[ContainerListResponse]:
    data = docker_service.list_containers(status_filter=status, name=name)
    return ApiResponse(
        action="list_docker_containers",
        message="Docker containers retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/containers/{container_id}",
    summary="Get Docker container detail",
    description="Get a compact detail view for a Docker container by name or ID.",
    operation_id="get_docker_container",
    response_model=ApiResponse[ContainerDetail],
)
async def get_docker_container(
    container_id: Annotated[
        str,
        Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID"),
    ],
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[ContainerDetail]:
    data = docker_service.get_container(container_id)
    return ApiResponse(
        action="get_docker_container",
        message="Docker container retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/containers/{container_id}/stats",
    summary="Get Docker container stats",
    description="Get CPU, memory, network, block IO, and PID stats for a running Docker container.",
    operation_id="get_docker_container_stats",
    response_model=ApiResponse[ContainerStatsResponse],
)
async def get_docker_container_stats(
    container_id: Annotated[str, Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID")],
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[ContainerStatsResponse]:
    data = docker_service.get_container_stats(container_id)
    return ApiResponse(
        action="get_docker_container_stats",
        message="Docker container stats retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/containers/{container_id}/logs",
    summary="Get Docker container logs",
    description="Get recent logs from a Docker container as an array of lines.",
    operation_id="get_docker_container_logs",
    response_model=ApiResponse[ContainerLogsResponse],
)
async def get_docker_container_logs(
    container_id: Annotated[str, Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID")],
    docker_service: DockerService = Depends(get_docker_service),
    settings=Depends(get_app_settings),
    tail: Annotated[int | None, Query(ge=1, description="Number of log lines to return")] = None,
    timestamps: Annotated[bool, Query(description="Include Docker timestamps in each log line")] = True,
) -> ApiResponse[ContainerLogsResponse]:
    resolved_tail = tail or settings.default_log_tail
    data = docker_service.get_container_logs(container_id, resolved_tail, timestamps)
    return ApiResponse(
        action="get_docker_container_logs",
        message="Docker container logs retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.post(
    "/containers/{container_id}/start",
    summary="Start Docker container",
    description="Start a Docker container if it is not already running.",
    operation_id="start_docker_container",
    response_model=ApiResponse[ContainerActionResponse],
)
async def start_docker_container(
    container_id: Annotated[str, Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID")],
    docker_service: DockerService = Depends(get_docker_service),
    _: ContainerActionRequest | None = Body(
        default=None,
        examples={
            "default": {
                "summary": "Optional request body",
                "value": {"reason": "Start application after maintenance", "request_id": "n8n-123"},
            }
        },
    ),
) -> ApiResponse[ContainerActionResponse]:
    data = docker_service.start_container(container_id)
    return ApiResponse(
        action="start_docker_container",
        message="Docker container start processed",
        data=data,
        timestamp=build_timestamp(),
    )


@router.post(
    "/containers/{container_id}/stop",
    summary="Stop Docker container",
    description="Stop a Docker container with a validated timeout and idempotent behavior.",
    operation_id="stop_docker_container",
    response_model=ApiResponse[ContainerActionResponse],
)
async def stop_docker_container(
    container_id: Annotated[str, Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID")],
    payload: StopRestartRequest = Body(
        ...,
        examples={
            "default": {
                "summary": "Stop request",
                "value": {"timeout_seconds": 10, "reason": "Maintenance", "request_id": "n8n-123"},
            }
        },
    ),
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[ContainerActionResponse]:
    data = docker_service.stop_container(container_id, payload.timeout_seconds)
    return ApiResponse(
        action="stop_docker_container",
        message="Docker container stop processed",
        data=data,
        timestamp=build_timestamp(),
    )


@router.post(
    "/containers/{container_id}/restart",
    summary="Restart Docker container",
    description="Restart a Docker container, reload its state, and return the latest status and health.",
    operation_id="restart_docker_container",
    response_model=ApiResponse[ContainerActionResponse],
)
async def restart_docker_container(
    container_id: Annotated[str, Path(pattern=CONTAINER_ID_PATTERN, description="Docker container name or ID")],
    payload: StopRestartRequest = Body(
        ...,
        examples={
            "default": {
                "summary": "Restart request",
                "value": {
                    "timeout_seconds": 10,
                    "reason": "Application is unhealthy",
                    "request_id": "n8n-123",
                },
            }
        },
    ),
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[ContainerActionResponse]:
    data = docker_service.restart_container(container_id, payload.timeout_seconds)
    return ApiResponse(
        action="restart_docker_container",
        message="Docker container restart processed",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/images",
    summary="List Docker images",
    description="List Docker images with compact metadata such as tags, size, and creation time.",
    operation_id="list_docker_images",
    response_model=ApiResponse[DockerImagesResponse],
)
async def list_docker_images(
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[DockerImagesResponse]:
    data = docker_service.list_images()
    return ApiResponse(
        action="list_docker_images",
        message="Docker images retrieved",
        data=data,
        timestamp=build_timestamp(),
    )


@router.get(
    "/usage",
    summary="Get Docker usage summary",
    description="Get usage counts for Docker containers, images, volumes, and networks.",
    operation_id="get_docker_usage",
    response_model=ApiResponse[DockerUsageResponse],
)
async def get_docker_usage(
    docker_service: DockerService = Depends(get_docker_service),
) -> ApiResponse[DockerUsageResponse]:
    data = docker_service.get_usage()
    return ApiResponse(
        action="get_docker_usage",
        message="Docker usage retrieved",
        data=data,
        timestamp=build_timestamp(),
    )
