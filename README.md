# DevOps Agent API

DevOps Agent API adalah REST API minimal untuk membaca kondisi host Linux dan Docker lokal, serta melakukan operasi dasar container yang aman untuk skenario MVP. Project ini ditujukan agar bisa langsung dipanggil dari n8n melalui HTTP Request Tool atau AI Agent Tool.

## Fitur MVP

- Health check dan readiness check.
- Ringkasan host, metrics host, dan proses teratas.
- Informasi Docker, daftar container, detail container, stats, logs, start, stop, restart.
- Daftar image Docker dan ringkasan penggunaan Docker.
- API key authentication pada semua endpoint `/api/v1/*`.
- OpenAPI/Swagger UI yang mudah dipakai dari n8n.

## Struktur Project

```text
devops-agent-api/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── security.py
│   ├── exceptions.py
│   ├── schemas/
│   │   ├── common.py
│   │   ├── host.py
│   │   └── docker.py
│   ├── routes/
│   │   ├── health.py
│   │   ├── host.py
│   │   └── docker.py
│   └── services/
│       ├── host_service.py
│       └── docker_service.py
├── tests/
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

## Konfigurasi `.env`

Salin `.env.example` menjadi `.env` lalu ubah API key sesuai kebutuhan:

```bash
cp .env.example .env
```

Variabel utama:

```env
APP_NAME=devops-agent-api
APP_VERSION=0.1.0
APP_ENV=development
APP_TIMEZONE=Asia/Jakarta
DEVOPS_API_KEY=change-this-key
DOCKER_HOST=unix:///var/run/docker.sock
DEFAULT_LOG_TAIL=100
MAX_LOG_TAIL=500
```

## Menjalankan Tanpa Docker

Install dependency lalu jalankan Uvicorn:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Swagger UI tersedia di `http://localhost:8080/docs`.

## Commit Convention

Project ini menggunakan Conventional Commits dengan `commitizen` agar history commit konsisten dan mudah dipakai untuk release automation di kemudian hari.

Format commit:

```text
type(scope): subject
```

Contoh:

```text
feat(api): add docker usage endpoint
fix(auth): return 401 for invalid api key
docs(readme): add n8n integration example
test(docker): cover restart container flow
chore(ci): update pre-commit hooks
```

Tipe yang umum dipakai:

- `feat`
- `fix`
- `docs`
- `refactor`
- `test`
- `chore`
- `build`
- `ci`
- `perf`

Setup hook lokal:

```bash
uv sync --extra dev
uv run pre-commit install
uv run pre-commit install --hook-type commit-msg
```

Membuat commit dengan bantuan prompt interaktif:

```bash
uv run cz commit
```

Validasi manual pesan commit:

```bash
uv run cz check --message "feat(api): add host metrics endpoint"
```

## Menjalankan Dengan Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

API akan tersedia di `http://localhost:8080`.

## Swagger UI

- Docs: `http://localhost:8080/docs`
- ReDoc: `http://localhost:8080/redoc`

## Contoh `curl`

Host metrics:

```bash
curl \
  -H "X-API-Key: change-this-key" \
  http://localhost:8080/api/v1/host/metrics
```

Daftar container running:

```bash
curl \
  -H "X-API-Key: change-this-key" \
  "http://localhost:8080/api/v1/docker/containers?status=running"
```

Restart container:

```bash
curl \
  -X POST \
  -H "X-API-Key: change-this-key" \
  -H "Content-Type: application/json" \
  -d '{
    "timeout_seconds": 10,
    "reason": "Container unhealthy",
    "request_id": "n8n-123"
  }' \
  http://localhost:8080/api/v1/docker/containers/backend-api/restart
```

## Integrasi n8n

### HTTP Request Tool: `get_host_metrics`

```text
Name:
get_host_metrics

Method:
GET

URL:
http://devops-agent-api:8080/api/v1/host/metrics

Header:
X-API-Key: {{$env.DEVOPS_AGENT_API_KEY}}
```

Deskripsi:

```text
Gunakan tool ini untuk mengambil kondisi CPU, RAM, swap, disk, uptime, dan load pada server host.

Tool bersifat read-only.

Gunakan ketika pengguna meminta:
- status server;
- penggunaan CPU;
- penggunaan memory;
- kapasitas disk;
- load server;
- kondisi umum host.
```

### HTTP Request Tool: `list_docker_containers`

```text
Name:
list_docker_containers

Method:
GET

URL:
http://devops-agent-api:8080/api/v1/docker/containers
```

Deskripsi:

```text
Gunakan tool ini untuk melihat daftar container Docker dan statusnya.

Gunakan parameter status jika pengguna hanya ingin melihat container running atau stopped.
```

### HTTP Request Tool: `get_docker_container_logs`

```text
Name:
get_docker_container_logs

Method:
GET

URL:
http://devops-agent-api:8080/api/v1/docker/containers/{{$fromAI("container_id")}}/logs

Query:
tail={{$fromAI("tail", "Jumlah baris log, maksimal 500", "number", 100)}}
```

Deskripsi:

```text
Gunakan tool ini untuk membaca log terbaru dari satu container Docker.

Input:
- container_id: nama atau ID container;
- tail: jumlah baris log.

Gunakan untuk troubleshooting sebelum melakukan restart.
```

### HTTP Request Tool: `restart_docker_container`

```text
Name:
restart_docker_container

Method:
POST

URL:
http://devops-agent-api:8080/api/v1/docker/containers/{{$fromAI("container_id")}}/restart
```

Body:

```json
{
  "timeout_seconds": 10,
  "reason": "{{$fromAI('reason')}}",
  "request_id": "{{$execution.id}}"
}
```

Deskripsi:

```text
Gunakan tool ini untuk me-restart container Docker.

Sebelum menggunakan tool:
1. pastikan container yang dimaksud benar;
2. periksa status container;
3. baca log jika container bermasalah;
4. minta konfirmasi pengguna sebelum restart.

Setelah restart, laporkan status terbaru container.
```

## Risiko Docker Socket

Mount `/var/run/docker.sock` memberikan hak istimewa tinggi terhadap host. Mode `:ro` pada bind mount tidak menjamin operasi Docker menjadi read-only, karena Docker API tetap dapat melakukan perubahan state container. Untuk MVP ini mount langsung masih dipakai agar implementasi sederhana, tetapi untuk production sebaiknya gunakan Docker Socket Proxy atau pemisahan hak akses yang lebih ketat.

## Daftar Endpoint

### Public

- `GET /health`
- `GET /ready`

### Protected

- `GET /api/v1/tools`
- `GET /api/v1/host/summary`
- `GET /api/v1/host/metrics`
- `GET /api/v1/host/processes`
- `GET /api/v1/docker/info`
- `GET /api/v1/docker/containers`
- `GET /api/v1/docker/containers/{container_id}`
- `GET /api/v1/docker/containers/{container_id}/stats`
- `GET /api/v1/docker/containers/{container_id}/logs`
- `POST /api/v1/docker/containers/{container_id}/start`
- `POST /api/v1/docker/containers/{container_id}/stop`
- `POST /api/v1/docker/containers/{container_id}/restart`
- `GET /api/v1/docker/images`
- `GET /api/v1/docker/usage`

## Testing

Unit test tidak membutuhkan Docker daemon nyata karena Docker SDK dimock:

```bash
pytest
```
