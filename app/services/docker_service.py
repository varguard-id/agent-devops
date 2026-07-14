from __future__ import annotations

from datetime import datetime
from typing import Callable

import docker
from docker.errors import APIError, DockerException, NotFound
from starlette import status

from app.config import Settings
from app.exceptions import AppError
from app.schemas.docker import (
    ContainerActionResponse,
    ContainerBlockIoStats,
    ContainerDetail,
    ContainerListItem,
    ContainerListResponse,
    ContainerLogsResponse,
    ContainerMemoryStats,
    ContainerMount,
    ContainerNetwork,
    ContainerNetworkStats,
    ContainerPort,
    ContainerResourceLimits,
    ContainerStatsResponse,
    DockerImageItem,
    DockerImagesResponse,
    DockerInfoSummary,
    DockerUsageContainers,
    DockerUsageImages,
    DockerUsageResponse,
    DockerUsageSimpleCount,
    DockerContainersCount,
    RestartPolicy,
)


def _mb(value: int | float) -> int:
    return int(value / 1024 / 1024)


def _round(value: float) -> float:
    return round(value, 2)


class DockerService:
    def __init__(self, settings: Settings, client_factory: Callable[[], docker.DockerClient] | None = None) -> None:
        self.settings = settings
        self.client_factory = client_factory or docker.from_env
        self._client: docker.DockerClient | None = None

    @property
    def client(self) -> docker.DockerClient:
        if self._client is None:
            self._client = self.client_factory()
        return self._client

    def ping(self) -> bool:
        try:
            return bool(self.client.ping())
        except DockerException:
            return False

    def get_info(self) -> DockerInfoSummary:
        client = self._require_client("get_docker_info")
        version_info = self._handle_docker_errors(lambda: client.version(), "get_docker_info")
        info = self._handle_docker_errors(lambda: client.info(), "get_docker_info")
        containers = self._handle_docker_errors(lambda: client.containers.list(all=True), "get_docker_info")
        images = self._handle_docker_errors(lambda: client.images.list(), "get_docker_info")
        counts = self._container_counts(containers)
        return DockerInfoSummary(
            docker_version=version_info.get("Version", "unknown"),
            api_version=version_info.get("ApiVersion", "unknown"),
            containers=DockerContainersCount(
                total=counts["total"],
                running=counts["running"],
                paused=counts["paused"],
                stopped=counts["stopped"],
            ),
            images=len(images),
            cpus=int(info.get("NCPU", 0)),
            memory_total_mb=_mb(info.get("MemTotal", 0)),
        )

    def list_containers(self, status_filter: str, name: str | None = None) -> ContainerListResponse:
        containers = self._handle_docker_errors(
            lambda: self._require_client("list_docker_containers").containers.list(all=True),
            "list_docker_containers",
        )
        result: list[ContainerListItem] = []
        normalized_name = name.lower() if name else None
        for container in containers:
            current_status = self._normalized_status(container)
            if not self._status_matches(current_status, status_filter):
                continue
            container_name = container.name
            if normalized_name and normalized_name not in container_name.lower():
                continue
            attrs = getattr(container, "attrs", {}) or {}
            result.append(
                ContainerListItem(
                    id=container.id[:12],
                    name=container_name,
                    image=self._image_name(container),
                    status=current_status,
                    health=self._health_status(attrs),
                    created_at=self._parse_datetime(attrs.get("Created")),
                    restart_count=int(attrs.get("RestartCount") or attrs.get("State", {}).get("Restarting", 0) or 0),
                    ports=self._extract_ports(attrs),
                )
            )
        return ContainerListResponse(count=len(result), containers=result)

    def get_container(self, container_id: str) -> ContainerDetail:
        container = self._get_container(container_id, "get_docker_container")
        attrs = container.attrs
        host_config = attrs.get("HostConfig", {})
        restart_policy = host_config.get("RestartPolicy", {})
        return ContainerDetail(
            id=container.id[:12],
            name=container.name,
            image=self._image_name(container),
            image_id=attrs.get("Image", ""),
            status=self._normalized_status(container),
            health=self._health_status(attrs),
            created_at=self._parse_datetime(attrs.get("Created")),
            started_at=self._parse_datetime(attrs.get("State", {}).get("StartedAt")),
            finished_at=self._parse_datetime(attrs.get("State", {}).get("FinishedAt")),
            restart_count=int(attrs.get("RestartCount") or 0),
            restart_policy=RestartPolicy(
                name=restart_policy.get("Name"),
                maximum_retry_count=int(restart_policy.get("MaximumRetryCount") or 0),
            ),
            resources=ContainerResourceLimits(
                memory_limit_mb=_mb(host_config["Memory"]) if host_config.get("Memory") else None,
                nano_cpus=host_config.get("NanoCpus"),
            ),
            networks=self._extract_networks(attrs),
            mounts=self._extract_mounts(attrs),
        )

    def get_container_stats(self, container_id: str) -> ContainerStatsResponse:
        container = self._get_container(container_id, "get_docker_container_stats")
        if self._normalized_status(container) != "running":
            raise AppError(
                message="Container is not running",
                code="CONTAINER_NOT_RUNNING",
                status_code=status.HTTP_409_CONFLICT,
                action="get_docker_container_stats",
                detail=f"Container {container.name} is not running",
            )
        stats = self._handle_docker_errors(
            lambda: container.stats(stream=False),
            "get_docker_container_stats",
        )
        cpu_percent = self._calculate_cpu_percent(stats)
        mem_usage = int(stats.get("memory_stats", {}).get("usage", 0))
        mem_limit = int(stats.get("memory_stats", {}).get("limit", 0))
        memory_percent = _round((mem_usage / mem_limit) * 100) if mem_limit else 0.0
        rx_bytes = 0
        tx_bytes = 0
        for network in stats.get("networks", {}).values():
            rx_bytes += int(network.get("rx_bytes", 0))
            tx_bytes += int(network.get("tx_bytes", 0))
        read_bytes = 0
        write_bytes = 0
        for entry in stats.get("blkio_stats", {}).get("io_service_bytes_recursive", []) or []:
            operation = str(entry.get("op", "")).lower()
            if operation == "read":
                read_bytes += int(entry.get("value", 0))
            elif operation == "write":
                write_bytes += int(entry.get("value", 0))

        return ContainerStatsResponse(
            container=container.name,
            status="running",
            cpu_percent=cpu_percent,
            memory=ContainerMemoryStats(
                usage_mb=_mb(mem_usage),
                limit_mb=_mb(mem_limit),
                percent=memory_percent,
            ),
            network=ContainerNetworkStats(
                rx_mb=_round(rx_bytes / 1024 / 1024),
                tx_mb=_round(tx_bytes / 1024 / 1024),
            ),
            block_io=ContainerBlockIoStats(
                read_mb=_round(read_bytes / 1024 / 1024),
                write_mb=_round(write_bytes / 1024 / 1024),
            ),
            pids=int(stats.get("pids_stats", {}).get("current", 0)),
        )

    def get_container_logs(self, container_id: str, tail: int, timestamps: bool) -> ContainerLogsResponse:
        container = self._get_container(container_id, "get_docker_container_logs")
        if tail < 1 or tail > self.settings.max_log_tail:
            raise AppError(
                message="Invalid tail parameter",
                code="INVALID_PARAMETER",
                status_code=status.HTTP_400_BAD_REQUEST,
                action="get_docker_container_logs",
                detail=f"tail must be between 1 and {self.settings.max_log_tail}",
            )
        raw_logs = self._handle_docker_errors(
            lambda: container.logs(tail=tail, timestamps=timestamps, stdout=True, stderr=True),
            "get_docker_container_logs",
        )
        text = raw_logs.decode("utf-8", errors="replace")
        truncated = False
        if len(text) > 50000:
            text = text[:50000]
            truncated = True
        lines = [line for line in text.splitlines() if line]
        return ContainerLogsResponse(container=container.name, tail=tail, logs=lines, truncated=truncated)

    def start_container(self, container_id: str) -> ContainerActionResponse:
        container = self._get_container(container_id, "start_docker_container")
        previous_status = self._normalized_status(container)
        if previous_status == "running":
            return ContainerActionResponse(
                container=container.name,
                previous_status=previous_status,
                current_status=previous_status,
                action_completed=False,
                message="Container is already running",
            )
        self._handle_docker_errors(container.start, "start_docker_container")
        self._handle_docker_errors(container.reload, "start_docker_container")
        return ContainerActionResponse(
            container=container.name,
            previous_status=previous_status,
            current_status=self._normalized_status(container),
            action_completed=True,
        )

    def stop_container(self, container_id: str, timeout_seconds: int) -> ContainerActionResponse:
        container = self._get_container(container_id, "stop_docker_container")
        previous_status = self._normalized_status(container)
        if previous_status == "stopped":
            return ContainerActionResponse(
                container=container.name,
                previous_status=previous_status,
                current_status=previous_status,
                action_completed=False,
                message="Container is already stopped",
            )
        self._handle_docker_errors(lambda: container.stop(timeout=timeout_seconds), "stop_docker_container")
        self._handle_docker_errors(container.reload, "stop_docker_container")
        return ContainerActionResponse(
            container=container.name,
            previous_status=previous_status,
            current_status=self._normalized_status(container),
            action_completed=True,
        )

    def restart_container(self, container_id: str, timeout_seconds: int) -> ContainerActionResponse:
        container = self._get_container(container_id, "restart_docker_container")
        previous_status = self._normalized_status(container)
        self._handle_docker_errors(lambda: container.restart(timeout=timeout_seconds), "restart_docker_container")
        self._handle_docker_errors(container.reload, "restart_docker_container")
        return ContainerActionResponse(
            container=container.name,
            previous_status=previous_status,
            current_status=self._normalized_status(container),
            health=self._health_status(container.attrs),
            action_completed=True,
        )

    def list_images(self) -> DockerImagesResponse:
        images = self._handle_docker_errors(
            lambda: self._require_client("list_docker_images").images.list(),
            "list_docker_images",
        )
        result = []
        for image in images:
            attrs = getattr(image, "attrs", {}) or {}
            result.append(
                DockerImageItem(
                    id=image.id,
                    short_id=image.short_id,
                    tags=image.tags or [],
                    size_mb=_mb(attrs.get("Size", 0)),
                    created_at=self._parse_datetime(attrs.get("Created")),
                )
            )
        return DockerImagesResponse(count=len(result), images=result)

    def get_usage(self) -> DockerUsageResponse:
        client = self._require_client("get_docker_usage")
        containers = self._handle_docker_errors(lambda: client.containers.list(all=True), "get_docker_usage")
        images = self._handle_docker_errors(lambda: client.images.list(), "get_docker_usage")
        volumes = self._handle_docker_errors(lambda: client.volumes.list(), "get_docker_usage")
        networks = self._handle_docker_errors(lambda: client.networks.list(), "get_docker_usage")
        counts = self._container_counts(containers)
        total_size = sum(int((getattr(image, "attrs", {}) or {}).get("Size", 0)) for image in images)
        dangling = 0
        for image in images:
            tags = image.tags or []
            if not tags or any(tag == "<none>:<none>" for tag in tags):
                dangling += 1
        return DockerUsageResponse(
            containers=DockerUsageContainers(
                total=counts["total"],
                running=counts["running"],
                stopped=counts["stopped"],
            ),
            images=DockerUsageImages(
                total=len(images),
                total_size_mb=_mb(total_size),
                dangling=dangling,
            ),
            volumes=DockerUsageSimpleCount(total=len(volumes)),
            networks=DockerUsageSimpleCount(total=len(networks)),
        )

    def _require_client(self, action: str) -> docker.DockerClient:
        try:
            return self.client
        except DockerException as exc:
            raise AppError(
                message="Docker daemon is unavailable",
                code="DOCKER_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                action=action,
                detail=str(exc),
            ) from exc

    def _handle_docker_errors(self, operation: Callable[[], object], action: str):
        try:
            return operation()
        except NotFound as exc:
            container_name = self._extract_missing_name(exc)
            raise AppError(
                message="Container not found",
                code="CONTAINER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
                action=action,
                detail=f"Container {container_name} was not found" if container_name else None,
            ) from exc
        except DockerException as exc:
            code = "DOCKER_UNAVAILABLE" if isinstance(exc, APIError) and exc.response is None else "DOCKER_OPERATION_FAILED"
            status_code = (
                status.HTTP_503_SERVICE_UNAVAILABLE
                if code == "DOCKER_UNAVAILABLE"
                else status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            message = "Docker daemon is unavailable" if code == "DOCKER_UNAVAILABLE" else "Docker operation failed"
            raise AppError(
                message=message,
                code=code,
                status_code=status_code,
                action=action,
                detail=str(exc),
            ) from exc

    def _get_container(self, container_id: str, action: str):
        client = self._require_client(action)
        return self._handle_docker_errors(lambda: client.containers.get(container_id), action)

    def _normalized_status(self, container) -> str:
        status_value = str((getattr(container, "attrs", {}) or {}).get("State", {}).get("Status") or container.status or "")
        lowered = status_value.lower()
        if lowered in {"created", "exited", "dead", "removing"}:
            return "stopped"
        return lowered or "unknown"

    def _status_matches(self, current_status: str, filter_status: str) -> bool:
        if filter_status == "all":
            return True
        return current_status == filter_status

    def _health_status(self, attrs: dict) -> str | None:
        return attrs.get("State", {}).get("Health", {}).get("Status")

    def _extract_ports(self, attrs: dict) -> list[ContainerPort]:
        ports = []
        for port in attrs.get("NetworkSettings", {}).get("Ports", {}) or {}:
            private_port, protocol = port.split("/", maxsplit=1)
            bindings = attrs.get("NetworkSettings", {}).get("Ports", {}).get(port) or [None]
            for binding in bindings:
                if binding is None:
                    ports.append(
                        ContainerPort(
                            private_port=int(private_port),
                            protocol=protocol,
                        )
                    )
                else:
                    ports.append(
                        ContainerPort(
                            private_port=int(private_port),
                            public_port=int(binding["HostPort"]) if binding.get("HostPort") else None,
                            protocol=protocol,
                            host_ip=binding.get("HostIp"),
                        )
                    )
        return ports

    def _extract_networks(self, attrs: dict) -> list[ContainerNetwork]:
        networks = []
        for network_name, network_data in (attrs.get("NetworkSettings", {}).get("Networks", {}) or {}).items():
            networks.append(
                ContainerNetwork(
                    name=network_name,
                    ip_address=network_data.get("IPAddress"),
                )
            )
        return networks

    def _extract_mounts(self, attrs: dict) -> list[ContainerMount]:
        mounts = []
        for mount in attrs.get("Mounts", []) or []:
            mounts.append(
                ContainerMount(
                    type=mount.get("Type", ""),
                    source=mount.get("Name") or mount.get("Source", ""),
                    destination=mount.get("Destination", ""),
                    mode=mount.get("Mode"),
                )
            )
        return mounts

    def _image_name(self, container) -> str:
        tags = getattr(container.image, "tags", None)
        if tags:
            return tags[0]
        return getattr(container.image, "short_id", "")

    def _container_counts(self, containers: list) -> dict[str, int]:
        counts = {"total": len(containers), "running": 0, "paused": 0, "stopped": 0}
        for container in containers:
            current_status = self._normalized_status(container)
            if current_status == "running":
                counts["running"] += 1
            elif current_status == "paused":
                counts["paused"] += 1
            else:
                counts["stopped"] += 1
        return counts

    def _calculate_cpu_percent(self, stats: dict) -> float:
        cpu_total = float(stats.get("cpu_stats", {}).get("cpu_usage", {}).get("total_usage", 0))
        prev_cpu_total = float(stats.get("precpu_stats", {}).get("cpu_usage", {}).get("total_usage", 0))
        system_total = float(stats.get("cpu_stats", {}).get("system_cpu_usage", 0))
        prev_system_total = float(stats.get("precpu_stats", {}).get("system_cpu_usage", 0))
        cpu_delta = cpu_total - prev_cpu_total
        system_delta = system_total - prev_system_total
        online_cpus = float(
            stats.get("cpu_stats", {}).get("online_cpus")
            or len(stats.get("cpu_stats", {}).get("cpu_usage", {}).get("percpu_usage", []) or [1])
        )
        if cpu_delta <= 0 or system_delta <= 0 or online_cpus <= 0:
            return 0.0
        return _round((cpu_delta / system_delta) * online_cpus * 100.0)

    def _parse_datetime(self, value: str | None) -> datetime | None:
        if not value or value.startswith("0001-01-01"):
            return None
        normalized = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None

    def _extract_missing_name(self, exc: Exception) -> str | None:
        text = str(exc)
        if ":" in text:
            return text.split(":")[-1].strip().strip("'")
        return None
