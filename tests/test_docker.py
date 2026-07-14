from types import SimpleNamespace

import pytest
from docker.errors import DockerException, NotFound


class FakeContainer:
    def __init__(self, status: str = "running") -> None:
        self.id = "a1b2c3d4e5f6zzzz"
        self.name = "backend-api"
        self.status = status
        self.image = SimpleNamespace(tags=["ghcr.io/example/backend:latest"], short_id="sha256:abc123")
        self.attrs = {
            "Created": "2026-07-14T08:00:00Z",
            "Image": "sha256:xyz",
            "RestartCount": 0,
            "State": {
                "Status": status,
                "StartedAt": "2026-07-14T08:00:05Z",
                "FinishedAt": "0001-01-01T00:00:00Z",
                "Health": {"Status": "healthy"},
            },
            "HostConfig": {
                "RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0},
                "Memory": 2147483648,
                "NanoCpus": 1000000000,
            },
            "NetworkSettings": {
                "Ports": {"8000/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8000"}]},
                "Networks": {"app-network": {"IPAddress": "172.20.0.3"}},
            },
            "Mounts": [
                {"Type": "volume", "Name": "backend-data", "Destination": "/app/data", "Mode": "rw"}
            ],
        }
        self.logs_called_with = None
        self.restarted = False

    def stats(self, stream: bool = False):
        assert stream is False
        return {
            "cpu_stats": {
                "cpu_usage": {"total_usage": 200, "percpu_usage": [100, 100]},
                "system_cpu_usage": 400,
                "online_cpus": 2,
            },
            "precpu_stats": {
                "cpu_usage": {"total_usage": 100, "percpu_usage": [50, 50]},
                "system_cpu_usage": 200,
            },
            "memory_stats": {"usage": 536870912, "limit": 2147483648},
            "networks": {"eth0": {"rx_bytes": 125829120, "tx_bytes": 44040192}},
            "blkio_stats": {
                "io_service_bytes_recursive": [
                    {"op": "Read", "value": 314572800},
                    {"op": "Write", "value": 78643200},
                ]
            },
            "pids_stats": {"current": 18},
        }

    def logs(self, **kwargs):
        self.logs_called_with = kwargs
        return b"2026-07-14T12:00:00Z Application started\n2026-07-14T12:01:00Z Database connected\n"

    def restart(self, timeout: int):
        self.restarted = True
        self.status = "running"
        self.attrs["State"]["Status"] = "running"
        self.attrs["State"]["Health"]["Status"] = "starting"
        assert timeout == 10

    def start(self):
        self.status = "running"
        self.attrs["State"]["Status"] = "running"

    def stop(self, timeout: int):
        self.status = "exited"
        self.attrs["State"]["Status"] = "exited"
        assert timeout == 10

    def reload(self):
        return None


class FakeContainersManager:
    def __init__(self, container: FakeContainer | None = None, missing: bool = False) -> None:
        self.container = container or FakeContainer()
        self.missing = missing

    def list(self, all: bool = True):
        assert all is True
        return [self.container]

    def get(self, container_id: str):
        if self.missing:
            raise NotFound("404 Client Error for http+docker://localhost/v1.46/containers/missing: Not Found")
        assert container_id in {"backend-api", "a1b2c3d4e5f6"}
        return self.container


class FakeClient:
    def __init__(self, container: FakeContainer | None = None, missing: bool = False) -> None:
        self.container = container or FakeContainer()
        self.containers = FakeContainersManager(container=self.container, missing=missing)
        self.images = SimpleNamespace(list=lambda: [])
        self.volumes = SimpleNamespace(list=lambda: [])
        self.networks = SimpleNamespace(list=lambda: [])

    def ping(self):
        return True

    def version(self):
        return {"Version": "27.0.3", "ApiVersion": "1.46"}

    def info(self):
        return {"NCPU": 8, "MemTotal": 17179869184}


@pytest.mark.asyncio
async def test_list_containers_with_mock(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.docker_service.docker.from_env", lambda: FakeClient())

    response = await client.get("/api/v1/docker/containers?status=running", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["count"] == 1
    assert body["data"]["containers"][0]["name"] == "backend-api"


@pytest.mark.asyncio
async def test_container_not_found(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.docker_service.docker.from_env", lambda: FakeClient(missing=True))

    response = await client.get("/api/v1/docker/containers/missing", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CONTAINER_NOT_FOUND"


@pytest.mark.asyncio
async def test_restart_container(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    container = FakeContainer()
    monkeypatch.setattr("app.services.docker_service.docker.from_env", lambda: FakeClient(container=container))

    response = await client.post(
        "/api/v1/docker/containers/backend-api/restart",
        headers=auth_headers,
        json={"timeout_seconds": 10, "reason": "Container unhealthy", "request_id": "n8n-123"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action_completed"] is True
    assert body["health"] == "starting"


@pytest.mark.asyncio
async def test_logs_tail_limit_validation(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.docker_service.docker.from_env", lambda: FakeClient())

    response = await client.get("/api/v1/docker/containers/backend-api/logs?tail=501", headers=auth_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_PARAMETER"


@pytest.mark.asyncio
async def test_timeout_seconds_validation(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.services.docker_service.docker.from_env", lambda: FakeClient())

    response = await client.post(
        "/api/v1/docker/containers/backend-api/restart",
        headers=auth_headers,
        json={"timeout_seconds": 0, "reason": "bad", "request_id": "n8n-123"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_PARAMETER"


@pytest.mark.asyncio
async def test_docker_daemon_unavailable(client, auth_headers, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "app.services.docker_service.docker.from_env",
        lambda: (_ for _ in ()).throw(DockerException("daemon unavailable")),
    )

    response = await client.get("/api/v1/docker/info", headers=auth_headers)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DOCKER_UNAVAILABLE"
