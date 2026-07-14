from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DockerContainersCount(BaseModel):
    total: int
    running: int
    paused: int = 0
    stopped: int


class DockerInfoSummary(BaseModel):
    docker_version: str
    api_version: str
    containers: DockerContainersCount
    images: int
    cpus: int
    memory_total_mb: int


class ContainerPort(BaseModel):
    private_port: int
    public_port: int | None = None
    protocol: str
    host_ip: str | None = None


class ContainerListItem(BaseModel):
    id: str
    name: str
    image: str
    status: str
    health: str | None = None
    created_at: datetime | None = None
    restart_count: int
    ports: list[ContainerPort] = Field(default_factory=list)


class ContainerListResponse(BaseModel):
    count: int
    containers: list[ContainerListItem]


class RestartPolicy(BaseModel):
    name: str | None = None
    maximum_retry_count: int = 0


class ContainerResourceLimits(BaseModel):
    memory_limit_mb: int | None = None
    nano_cpus: int | None = None


class ContainerNetwork(BaseModel):
    name: str
    ip_address: str | None = None


class ContainerMount(BaseModel):
    type: str
    source: str
    destination: str
    mode: str | None = None


class ContainerDetail(BaseModel):
    id: str
    name: str
    image: str
    image_id: str
    status: str
    health: str | None = None
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    restart_count: int
    restart_policy: RestartPolicy
    resources: ContainerResourceLimits
    networks: list[ContainerNetwork] = Field(default_factory=list)
    mounts: list[ContainerMount] = Field(default_factory=list)


class ContainerMemoryStats(BaseModel):
    usage_mb: int
    limit_mb: int
    percent: float


class ContainerNetworkStats(BaseModel):
    rx_mb: float
    tx_mb: float


class ContainerBlockIoStats(BaseModel):
    read_mb: float
    write_mb: float


class ContainerStatsResponse(BaseModel):
    container: str
    status: str
    cpu_percent: float
    memory: ContainerMemoryStats
    network: ContainerNetworkStats
    block_io: ContainerBlockIoStats
    pids: int


class ContainerLogsResponse(BaseModel):
    container: str
    tail: int
    logs: list[str]
    truncated: bool


class ContainerActionRequest(BaseModel):
    reason: str | None = Field(default=None, examples=["Start application after maintenance"])
    request_id: str | None = Field(default=None, examples=["n8n-123"])


class StopRestartRequest(ContainerActionRequest):
    timeout_seconds: int = Field(default=10, ge=1, le=60, examples=[10])


class ContainerActionResponse(BaseModel):
    container: str
    previous_status: str
    current_status: str
    action_completed: bool
    message: str | None = None
    health: str | None = None


class DockerImageItem(BaseModel):
    id: str
    short_id: str
    tags: list[str]
    size_mb: int
    created_at: datetime | None = None


class DockerImagesResponse(BaseModel):
    count: int
    images: list[DockerImageItem]


class DockerUsageContainers(BaseModel):
    total: int
    running: int
    stopped: int


class DockerUsageImages(BaseModel):
    total: int
    total_size_mb: int
    dangling: int


class DockerUsageSimpleCount(BaseModel):
    total: int


class DockerUsageResponse(BaseModel):
    containers: DockerUsageContainers
    images: DockerUsageImages
    volumes: DockerUsageSimpleCount
    networks: DockerUsageSimpleCount

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "containers": {"total": 10, "running": 8, "stopped": 2},
                "images": {"total": 15, "total_size_mb": 12500, "dangling": 3},
                "volumes": {"total": 8},
                "networks": {"total": 6},
            }
        }
    )
