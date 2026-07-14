import pytest


@pytest.mark.asyncio
async def test_host_summary(client, auth_headers):
    response = await client.get("/api/v1/host/summary", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["action"] == "get_host_summary"
    assert "hostname" in body["data"]
    assert "cpu_cores" in body["data"]


@pytest.mark.asyncio
async def test_host_metrics(client, auth_headers):
    response = await client.get("/api/v1/host/metrics", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert set(body["data"].keys()) == {"cpu", "memory", "swap", "disk"}
