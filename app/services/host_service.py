from __future__ import annotations

import platform
import socket
from datetime import datetime
from typing import Literal

import psutil

from app.config import Settings
from app.exceptions import AppError
from app.schemas.host import (
    CpuCores,
    CpuMetrics,
    DiskMetrics,
    HostMetrics,
    HostProcess,
    HostProcessesResponse,
    HostSummary,
    MemoryMetrics,
    SwapMetrics,
)

IGNORED_FILESYSTEMS = {"tmpfs", "devtmpfs", "overlay", "squashfs"}


def _mb(value: int | float) -> int:
    return int(value / 1024 / 1024)


def _gb(value: int | float) -> int:
    return int(value / 1024 / 1024 / 1024)


def _round(value: float) -> float:
    return round(value, 2)


class HostService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_summary(self) -> HostSummary:
        boot_time = datetime.fromtimestamp(psutil.boot_time(), tz=self.settings.timezone)
        uptime_seconds = int(datetime.now(tz=self.settings.timezone).timestamp() - psutil.boot_time())
        cpu_physical = psutil.cpu_count(logical=False) or 0
        cpu_logical = psutil.cpu_count(logical=True) or 0
        platform_name = self._platform_name()
        return HostSummary(
            hostname=socket.gethostname(),
            os=platform.system(),
            platform=platform_name,
            kernel=platform.release(),
            architecture=platform.machine(),
            boot_time=boot_time,
            uptime_seconds=uptime_seconds,
            cpu_cores=CpuCores(physical=cpu_physical, logical=cpu_logical),
        )

    def get_metrics(self) -> HostMetrics:
        try:
            load_1m, load_5m, load_15m = psutil.getloadavg()
            virtual_memory = psutil.virtual_memory()
            swap = psutil.swap_memory()
            cpu = CpuMetrics(
                usage_percent=_round(psutil.cpu_percent(interval=0.1)),
                physical_cores=psutil.cpu_count(logical=False) or 0,
                logical_cores=psutil.cpu_count(logical=True) or 0,
                load_1m=_round(load_1m),
                load_5m=_round(load_5m),
                load_15m=_round(load_15m),
            )
            memory = MemoryMetrics(
                total_mb=_mb(virtual_memory.total),
                used_mb=_mb(virtual_memory.used),
                available_mb=_mb(virtual_memory.available),
                usage_percent=_round(virtual_memory.percent),
            )
            swap_metrics = SwapMetrics(
                total_mb=_mb(swap.total),
                used_mb=_mb(swap.used),
                free_mb=_mb(swap.free),
                usage_percent=_round(swap.percent),
            )
            disk_metrics = self._get_disk_metrics()
        except Exception as exc:  # pragma: no cover - defensive path
            raise AppError(
                message="Failed to retrieve host metrics",
                code="HOST_METRICS_FAILED",
                status_code=500,
                action="get_host_metrics",
                detail=str(exc),
            ) from exc

        return HostMetrics(cpu=cpu, memory=memory, swap=swap_metrics, disk=disk_metrics)

    def get_processes(self, sort_by: Literal["cpu", "memory"], limit: int) -> HostProcessesResponse:
        processes: list[HostProcess] = []
        for process in psutil.process_iter(
            attrs=["pid", "name", "username", "cpu_percent", "memory_percent", "status"]
        ):
            try:
                info = process.info
                processes.append(
                    HostProcess(
                        pid=info["pid"],
                        name=info.get("name") or "",
                        username=info.get("username"),
                        cpu_percent=_round(float(info.get("cpu_percent") or 0.0)),
                        memory_percent=_round(float(info.get("memory_percent") or 0.0)),
                        status=info.get("status") or "unknown",
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        key_name = "cpu_percent" if sort_by == "cpu" else "memory_percent"
        sorted_processes = sorted(processes, key=lambda item: getattr(item, key_name), reverse=True)
        limited = sorted_processes[:limit]
        return HostProcessesResponse(sort_by=sort_by, count=len(limited), processes=limited)

    def _get_disk_metrics(self) -> list[DiskMetrics]:
        disks: list[DiskMetrics] = []
        seen_mounts: set[str] = set()
        for partition in psutil.disk_partitions(all=False):
            if partition.mountpoint in seen_mounts:
                continue
            if partition.fstype.lower() in IGNORED_FILESYSTEMS:
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except PermissionError:
                continue
            seen_mounts.add(partition.mountpoint)
            disks.append(
                DiskMetrics(
                    device=partition.device,
                    mountpoint=partition.mountpoint,
                    filesystem=partition.fstype,
                    total_gb=_gb(usage.total),
                    used_gb=_gb(usage.used),
                    free_gb=_gb(usage.free),
                    usage_percent=_round(usage.percent),
                )
            )
        return disks

    def _platform_name(self) -> str:
        if hasattr(platform, "freedesktop_os_release"):
            try:
                os_release = platform.freedesktop_os_release()
                pretty_name = os_release.get("PRETTY_NAME")
                if pretty_name:
                    return pretty_name
            except OSError:
                return platform.platform()
        return platform.platform()
