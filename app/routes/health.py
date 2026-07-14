from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.schemas.common import ToolDefinition, ToolsResponse
from app.security import get_app_settings, verify_api_key
from app.services.docker_service import DockerService


public_router = APIRouter(tags=["health"])
protected_router = APIRouter(prefix="/api/v1", tags=["tools"], dependencies=[Depends(verify_api_key)])


async def get_docker_service(settings: Settings = Depends(get_app_settings)) -> DockerService:
    return DockerService(settings=settings)


@public_router.get(
    "/health",
    summary="Health check",
    description="Return API liveness status without requiring authentication.",
    operation_id="health_check",
)
async def health(settings: Settings = Depends(get_app_settings)) -> dict[str, str]:
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@public_router.get(
    "/ready",
    summary="Readiness check",
    description="Return API readiness and Docker availability without requiring authentication.",
    operation_id="readiness_check",
)
async def ready(docker_service: DockerService = Depends(get_docker_service)) -> dict[str, object]:
    docker_ready = docker_service.ping()
    return {
        "status": "ready" if docker_ready else "degraded",
        "checks": {"api": True, "docker": docker_ready},
    }


@protected_router.get(
    "/tools",
    summary="List available tools",
    description="Describe available API tools for n8n or AI agents.",
    operation_id="list_api_tools",
    response_model=ToolsResponse,
)
async def list_tools() -> ToolsResponse:
    return ToolsResponse(
        tools=[
            ToolDefinition(
                name="get_host_summary",
                description="Get basic information about the local Linux host",
                method="GET",
                path="/api/v1/host/summary",
                risk="read",
            ),
            ToolDefinition(
                name="get_host_metrics",
                description="Get CPU, memory, swap, disk and load metrics from the local Linux host",
                method="GET",
                path="/api/v1/host/metrics",
                risk="read",
            ),
            ToolDefinition(
                name="get_host_processes",
                description="Get top host processes sorted by CPU or memory usage",
                method="GET",
                path="/api/v1/host/processes",
                risk="read",
            ),
            ToolDefinition(
                name="list_docker_containers",
                description="List Docker containers and their current status",
                method="GET",
                path="/api/v1/docker/containers",
                risk="read",
            ),
            ToolDefinition(
                name="get_docker_container_logs",
                description="Get recent logs from a Docker container",
                method="GET",
                path="/api/v1/docker/containers/{container_id}/logs",
                risk="read",
            ),
            ToolDefinition(
                name="restart_docker_container",
                description="Restart a Docker container and return its latest status",
                method="POST",
                path="/api/v1/docker/containers/{container_id}/restart",
                risk="medium",
            ),
        ]
    )
