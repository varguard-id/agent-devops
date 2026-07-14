from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CpuCores(BaseModel):
    physical: int
    logical: int


class HostSummary(BaseModel):
    hostname: str
    os: str
    platform: str
    kernel: str
    architecture: str
    boot_time: datetime
    uptime_seconds: int
    cpu_cores: CpuCores


class CpuMetrics(BaseModel):
    usage_percent: float
    physical_cores: int
    logical_cores: int
    load_1m: float
    load_5m: float
    load_15m: float


class MemoryMetrics(BaseModel):
    total_mb: int
    used_mb: int
    available_mb: int
    usage_percent: float


class SwapMetrics(BaseModel):
    total_mb: int
    used_mb: int
    free_mb: int
    usage_percent: float


class DiskMetrics(BaseModel):
    device: str
    mountpoint: str
    filesystem: str
    total_gb: int
    used_gb: int
    free_gb: int
    usage_percent: float


class HostMetrics(BaseModel):
    cpu: CpuMetrics
    memory: MemoryMetrics
    swap: SwapMetrics
    disk: list[DiskMetrics]


class HostProcess(BaseModel):
    pid: int
    name: str
    username: str | None = None
    cpu_percent: float
    memory_percent: float
    status: str


class HostProcessesResponse(BaseModel):
    sort_by: Literal["cpu", "memory"]
    count: int
    processes: list[HostProcess]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "sort_by": "cpu",
                "count": 1,
                "processes": [
                    {
                        "pid": 1201,
                        "name": "python",
                        "username": "app",
                        "cpu_percent": 25.2,
                        "memory_percent": 12.5,
                        "status": "running",
                    }
                ],
            }
        }
    )
