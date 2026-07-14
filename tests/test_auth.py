import pytest


@pytest.mark.asyncio
async def test_api_key_missing(client):
    response = await client.get("/api/v1/host/summary")

    assert response.status_code == 401
    assert response.json()["success"] is False
    assert response.json()["message"] == "Invalid API key"
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_api_key_invalid(client):
    response = await client.get("/api/v1/host/summary", headers={"X-API-Key": "wrong-key"})

    assert response.status_code == 401
    assert response.json()["success"] is False
    assert response.json()["message"] == "Invalid API key"
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_api_key_valid(client, auth_headers):
    response = await client.get("/api/v1/tools", headers=auth_headers)

    assert response.status_code == 200
    assert "tools" in response.json()
