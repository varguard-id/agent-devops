Berikut prompt yang dipersempit untuk membuat **API minimal monitoring host server dan Docker**, agar cepat diimplementasikan dan langsung dapat dipanggil dari n8n.

# TUGAS

Buat REST API minimal bernama **DevOps Agent API** untuk membaca kondisi host Linux dan Docker yang sedang berjalan.

API akan digunakan oleh n8n melalui HTTP Request Tool atau AI Agent Tool.

Gunakan teknologi:

* Python 3.12
* FastAPI
* Pydantic
* Uvicorn
* psutil
* Docker SDK for Python
* Docker Compose
* API key authentication

Target deployment:

* Ubuntu Server
* Docker Compose
* Satu server lokal terlebih dahulu
* Belum mendukung multi-server atau SSH

---

# TUJUAN MVP

API hanya perlu menyediakan fungsi berikut:

1. Health check API.
2. Informasi dasar host.
3. Monitoring CPU host.
4. Monitoring RAM dan swap.
5. Monitoring disk.
6. Monitoring uptime dan load average.
7. Daftar container Docker.
8. Detail container Docker.
9. Statistik resource container.
10. Log container.
11. Start container.
12. Stop container.
13. Restart container.
14. Daftar Docker image.
15. Ringkasan penggunaan Docker.

Jangan implementasikan dahulu:

* SSH remote server
* Kubernetes
* database management
* Docker Compose deployment
* arbitrary shell command
* file management
* systemd management
* NGINX management
* backup dan restore
* confirmation token
* Redis
* PostgreSQL
* asynchronous worker
* multi-tenant
* multi-server

Prioritaskan API yang sederhana, aman, modular, dan dapat langsung digunakan.

---

# STRUKTUR PROJECT

Gunakan struktur berikut:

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
│   ├── test_health.py
│   ├── test_auth.py
│   ├── test_host.py
│   └── test_docker.py
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

Route hanya menangani request dan response.

Logika monitoring harus ditempatkan di service layer.

---

# KONFIGURASI

Gunakan environment variable berikut:

```text
APP_NAME=devops-agent-api
APP_VERSION=0.1.0
APP_ENV=development
APP_TIMEZONE=Asia/Jakarta

DEVOPS_API_KEY=change-this-key

DOCKER_HOST=unix:///var/run/docker.sock

DEFAULT_LOG_TAIL=100
MAX_LOG_TAIL=500
```

Gunakan Pydantic Settings untuk membaca konfigurasi.

---

# AUTENTIKASI

Gunakan API key melalui header:

```text
X-API-Key: secret-key
```

Semua endpoint `/api/v1/*` wajib menggunakan API key.

Endpoint berikut tidak memerlukan autentikasi:

```text
GET /health
GET /ready
```

Jika API key tidak tersedia atau salah, kembalikan:

```json
{
  "success": false,
  "message": "Invalid API key",
  "error": {
    "code": "UNAUTHORIZED"
  }
}
```

Gunakan HTTP status `401`.

Jangan pernah menampilkan nilai API key dalam response atau log.

---

# FORMAT RESPONSE

Gunakan format response konsisten.

Response sukses:

```json
{
  "success": true,
  "action": "get_host_summary",
  "message": "Host summary retrieved",
  "data": {},
  "timestamp": "2026-07-14T14:00:00+07:00"
}
```

Response gagal:

```json
{
  "success": false,
  "action": "get_container",
  "message": "Container not found",
  "error": {
    "code": "CONTAINER_NOT_FOUND",
    "detail": "Container backend-api was not found"
  },
  "timestamp": "2026-07-14T14:00:00+07:00"
}
```

Jangan mengembalikan stack trace kepada client.

---

# HEALTH ENDPOINT

Implementasikan:

```text
GET /health
```

Response:

```json
{
  "status": "healthy",
  "service": "devops-agent-api",
  "version": "0.1.0"
}
```

Implementasikan:

```text
GET /ready
```

Endpoint `/ready` harus memeriksa apakah Docker daemon dapat diakses.

Contoh response:

```json
{
  "status": "ready",
  "checks": {
    "api": true,
    "docker": true
  }
}
```

Jika Docker tidak tersedia, API tetap boleh hidup, tetapi `/ready` mengembalikan status:

```json
{
  "status": "degraded",
  "checks": {
    "api": true,
    "docker": false
  }
}
```

---

# HOST ENDPOINT

## Ringkasan host

Implementasikan:

```text
GET /api/v1/host/summary
```

Gunakan:

* `platform`
* `socket`
* `psutil`

Response data:

```json
{
  "hostname": "server-01",
  "os": "Linux",
  "platform": "Ubuntu 24.04",
  "kernel": "6.8.0",
  "architecture": "x86_64",
  "boot_time": "2026-07-01T10:00:00+07:00",
  "uptime_seconds": 1134000,
  "cpu_cores": {
    "physical": 4,
    "logical": 8
  }
}
```

---

## Metrics host

Implementasikan:

```text
GET /api/v1/host/metrics
```

Response data:

```json
{
  "cpu": {
    "usage_percent": 34.2,
    "physical_cores": 4,
    "logical_cores": 8,
    "load_1m": 1.2,
    "load_5m": 0.9,
    "load_15m": 0.7
  },
  "memory": {
    "total_mb": 16384,
    "used_mb": 9216,
    "available_mb": 7168,
    "usage_percent": 56.25
  },
  "swap": {
    "total_mb": 2048,
    "used_mb": 100,
    "free_mb": 1948,
    "usage_percent": 4.88
  },
  "disk": [
    {
      "device": "/dev/sda1",
      "mountpoint": "/",
      "filesystem": "ext4",
      "total_gb": 100,
      "used_gb": 72,
      "free_gb": 28,
      "usage_percent": 72
    }
  ]
}
```

Hanya tampilkan disk dengan filesystem nyata.

Abaikan mount seperti:

```text
tmpfs
devtmpfs
overlay
squashfs
```

Tangani permission error tanpa membuat seluruh request gagal.

---

## Proses teratas

Implementasikan:

```text
GET /api/v1/host/processes
```

Query parameter:

```text
sort_by=cpu
limit=10
```

Nilai `sort_by`:

```text
cpu
memory
```

Batas `limit`:

```text
1 sampai 50
```

Response data:

```json
{
  "sort_by": "cpu",
  "count": 10,
  "processes": [
    {
      "pid": 1201,
      "name": "python",
      "username": "app",
      "cpu_percent": 25.2,
      "memory_percent": 12.5,
      "status": "running"
    }
  ]
}
```

Tangani proses yang hilang saat pembacaan menggunakan exception psutil seperti:

```text
NoSuchProcess
AccessDenied
ZombieProcess
```

---

# DOCKER ENDPOINT

Gunakan Docker SDK for Python.

Inisialisasi client menggunakan:

```python
docker.from_env()
```

Jangan menggunakan command shell untuk mengakses Docker.

---

## Informasi Docker

Implementasikan:

```text
GET /api/v1/docker/info
```

Response data ringkas:

```json
{
  "docker_version": "27.0.3",
  "api_version": "1.46",
  "containers": {
    "total": 10,
    "running": 8,
    "paused": 0,
    "stopped": 2
  },
  "images": 15,
  "cpus": 8,
  "memory_total_mb": 16384
}
```

---

## Daftar container

Implementasikan:

```text
GET /api/v1/docker/containers
```

Query parameter:

```text
status=all
```

Nilai:

```text
all
running
stopped
paused
restarting
```

Tambahkan query:

```text
name=
```

Response data:

```json
{
  "count": 2,
  "containers": [
    {
      "id": "a1b2c3d4e5f6",
      "name": "backend-api",
      "image": "ghcr.io/example/backend:latest",
      "status": "running",
      "health": "healthy",
      "created_at": "2026-07-14T08:00:00Z",
      "restart_count": 0,
      "ports": [
        {
          "private_port": 8000,
          "public_port": 8000,
          "protocol": "tcp",
          "host_ip": "0.0.0.0"
        }
      ]
    }
  ]
}
```

Jika healthcheck tidak tersedia, gunakan:

```json
{
  "health": null
}
```

Jangan mengembalikan seluruh hasil `container.attrs`.

---

## Detail container

Implementasikan:

```text
GET /api/v1/docker/containers/{container_id}
```

`container_id` dapat berupa:

* container ID;
* nama container.

Response data:

```json
{
  "id": "a1b2c3d4e5f6",
  "name": "backend-api",
  "image": "ghcr.io/example/backend:latest",
  "image_id": "sha256:...",
  "status": "running",
  "health": "healthy",
  "created_at": "2026-07-14T08:00:00Z",
  "started_at": "2026-07-14T08:00:05Z",
  "finished_at": null,
  "restart_count": 0,
  "restart_policy": {
    "name": "unless-stopped",
    "maximum_retry_count": 0
  },
  "resources": {
    "memory_limit_mb": 2048,
    "nano_cpus": 1000000000
  },
  "networks": [
    {
      "name": "app-network",
      "ip_address": "172.20.0.3"
    }
  ],
  "mounts": [
    {
      "type": "volume",
      "source": "backend-data",
      "destination": "/app/data",
      "mode": "rw"
    }
  ]
}
```

Jangan mengembalikan environment variable container karena dapat mengandung secret.

---

## Statistik container

Implementasikan:

```text
GET /api/v1/docker/containers/{container_id}/stats
```

Gunakan:

```python
container.stats(stream=False)
```

Hitung:

* CPU percent;
* memory usage;
* memory limit;
* memory percent;
* network receive;
* network transmit;
* block read;
* block write;
* jumlah process.

Response data:

```json
{
  "container": "backend-api",
  "status": "running",
  "cpu_percent": 12.5,
  "memory": {
    "usage_mb": 512,
    "limit_mb": 2048,
    "percent": 25
  },
  "network": {
    "rx_mb": 120,
    "tx_mb": 42
  },
  "block_io": {
    "read_mb": 300,
    "write_mb": 75
  },
  "pids": 18
}
```

Jika container tidak berjalan, kembalikan status `409 Conflict`.

---

## Log container

Implementasikan:

```text
GET /api/v1/docker/containers/{container_id}/logs
```

Query parameter:

```text
tail=100
timestamps=true
```

Aturan:

* default `tail=100`;
* minimum `tail=1`;
* maksimum `tail=500`;
* default `timestamps=true`.

Response data:

```json
{
  "container": "backend-api",
  "tail": 100,
  "logs": [
    "2026-07-14T12:00:00Z Application started",
    "2026-07-14T12:01:00Z Database connected"
  ],
  "truncated": false
}
```

Pisahkan log menjadi array baris agar mudah digunakan oleh n8n.

Batasi total output maksimal 50.000 karakter.

Jika dipotong:

```json
{
  "truncated": true
}
```

Jangan mengembalikan binary data.

---

## Start container

Implementasikan:

```text
POST /api/v1/docker/containers/{container_id}/start
```

Body opsional:

```json
{
  "reason": "Start application after maintenance",
  "request_id": "n8n-123"
}
```

Setelah start:

1. reload status container;
2. periksa status terbaru;
3. kembalikan hasil.

Response:

```json
{
  "container": "backend-api",
  "previous_status": "exited",
  "current_status": "running",
  "action_completed": true
}
```

Jika container sudah berjalan, jangan error.

Kembalikan status idempotent:

```json
{
  "action_completed": false,
  "message": "Container is already running"
}
```

---

## Stop container

Implementasikan:

```text
POST /api/v1/docker/containers/{container_id}/stop
```

Body:

```json
{
  "timeout_seconds": 10,
  "reason": "Maintenance",
  "request_id": "n8n-123"
}
```

Validasi:

```text
timeout_seconds minimal 1
timeout_seconds maksimal 60
```

Jika container sudah berhenti, jangan error.

---

## Restart container

Implementasikan:

```text
POST /api/v1/docker/containers/{container_id}/restart
```

Body:

```json
{
  "timeout_seconds": 10,
  "reason": "Application is unhealthy",
  "request_id": "n8n-123"
}
```

Setelah restart:

1. reload container;
2. periksa status;
3. periksa health jika tersedia;
4. kembalikan hasil.

Response:

```json
{
  "container": "backend-api",
  "previous_status": "running",
  "current_status": "running",
  "health": "starting",
  "action_completed": true
}
```

---

## Daftar image

Implementasikan:

```text
GET /api/v1/docker/images
```

Response:

```json
{
  "count": 2,
  "images": [
    {
      "id": "sha256:abc123",
      "short_id": "sha256:abc123",
      "tags": [
        "ghcr.io/example/backend:latest"
      ],
      "size_mb": 780,
      "created_at": "2026-07-10T10:00:00Z"
    }
  ]
}
```

Jangan implementasikan hapus image pada MVP.

---

## Ringkasan Docker usage

Implementasikan:

```text
GET /api/v1/docker/usage
```

Response:

```json
{
  "containers": {
    "total": 10,
    "running": 8,
    "stopped": 2
  },
  "images": {
    "total": 15,
    "total_size_mb": 12500,
    "dangling": 3
  },
  "volumes": {
    "total": 8
  },
  "networks": {
    "total": 6
  }
}
```

Tidak perlu menghitung reclaimable storage secara kompleks pada versi awal.

---

# ERROR HANDLING

Buat error code berikut:

```text
UNAUTHORIZED
DOCKER_UNAVAILABLE
CONTAINER_NOT_FOUND
CONTAINER_NOT_RUNNING
INVALID_PARAMETER
HOST_METRICS_FAILED
DOCKER_OPERATION_FAILED
INTERNAL_ERROR
```

Gunakan HTTP status:

```text
400 untuk parameter tidak valid
401 untuk API key salah
404 untuk container tidak ditemukan
409 untuk konflik status
500 untuk internal error
503 jika Docker daemon tidak tersedia
```

Jangan mengembalikan stack trace.

---

# OPENAPI UNTUK N8N

Pastikan setiap endpoint memiliki:

* `summary`;
* `description`;
* `operation_id`;
* tag;
* request example;
* response example.

Gunakan operation ID:

```text
get_host_summary
get_host_metrics
get_host_processes
get_docker_info
list_docker_containers
get_docker_container
get_docker_container_stats
get_docker_container_logs
start_docker_container
stop_docker_container
restart_docker_container
list_docker_images
get_docker_usage
```

Operation ID harus unik dan mudah dipahami AI Agent.

---

# ENDPOINT TOOLS

Implementasikan:

```text
GET /api/v1/tools
```

Response:

```json
{
  "tools": [
    {
      "name": "get_host_metrics",
      "description": "Get CPU, memory, swap, disk and load metrics from the local Linux host",
      "method": "GET",
      "path": "/api/v1/host/metrics",
      "risk": "read"
    },
    {
      "name": "restart_docker_container",
      "description": "Restart a Docker container and return its latest status",
      "method": "POST",
      "path": "/api/v1/docker/containers/{container_id}/restart",
      "risk": "medium"
    }
  ]
}
```

Endpoint ini membantu n8n atau AI Agent memahami tools yang tersedia.

---

# DOCKERFILE

Buat Dockerfile menggunakan Python slim.

Contoh ketentuan:

* Python 3.12 slim;
* install dependency dari `pyproject.toml`;
* jalankan menggunakan non-root user;
* expose port 8080;
* gunakan Uvicorn;
* tambahkan healthcheck.

Command:

```text
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

---

# DOCKER COMPOSE

Buat:

```yaml
services:
  devops-agent-api:
    build: .
    container_name: devops-agent-api
    restart: unless-stopped
    env_file:
      - .env
    ports:
      - "8080:8080"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Perhatikan bahwa mount Docker socket dengan mode `ro` tidak selalu mencegah operasi perubahan melalui API Docker.

Jelaskan dalam README bahwa akses Docker socket memberikan hak tinggi terhadap host.

Untuk MVP, mount langsung masih diperbolehkan.

Untuk production, rekomendasikan penggunaan Docker Socket Proxy.

---

# DEPENDENCY

Gunakan dependency berikut:

```text
fastapi
uvicorn[standard]
pydantic
pydantic-settings
psutil
docker
python-dotenv
pytest
pytest-asyncio
httpx
ruff
mypy
```

Gunakan `pyproject.toml`.

---

# TESTING

Buat test minimal untuk:

1. `/health`.
2. API key tidak tersedia.
3. API key salah.
4. API key benar.
5. Host summary.
6. Host metrics.
7. Daftar container dengan Docker client mock.
8. Container tidak ditemukan.
9. Restart container.
10. Validasi batas `tail`.
11. Validasi batas `timeout_seconds`.
12. Docker daemon tidak tersedia.

Mock Docker SDK pada unit test.

Test tidak boleh bergantung pada Docker daemon nyata.

---

# README

README harus menjelaskan:

1. Tujuan project.
2. Struktur project.
3. Cara membuat `.env`.
4. Cara menjalankan tanpa Docker.
5. Cara menjalankan dengan Docker Compose.
6. Cara mengakses Swagger UI.
7. Contoh penggunaan curl.
8. Contoh integrasi n8n.
9. Risiko Docker socket.
10. Daftar endpoint.

Swagger UI tersedia di:

```text
http://localhost:8080/docs
```

Contoh curl:

```bash
curl \
  -H "X-API-Key: change-this-key" \
  http://localhost:8080/api/v1/host/metrics
```

Contoh daftar container:

```bash
curl \
  -H "X-API-Key: change-this-key" \
  "http://localhost:8080/api/v1/docker/containers?status=running"
```

Contoh restart container:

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

---

# INTEGRASI N8N

Tambahkan contoh konfigurasi HTTP Request Tool.

## Get host metrics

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

Deskripsi tool:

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

## List Docker containers

```text
Name:
list_docker_containers

Method:
GET

URL:
http://devops-agent-api:8080/api/v1/docker/containers
```

Deskripsi tool:

```text
Gunakan tool ini untuk melihat daftar container Docker dan statusnya.

Gunakan parameter status jika pengguna hanya ingin melihat container running atau stopped.
```

## Get container logs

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

Deskripsi tool:

```text
Gunakan tool ini untuk membaca log terbaru dari satu container Docker.

Input:
- container_id: nama atau ID container;
- tail: jumlah baris log.

Gunakan untuk troubleshooting sebelum melakukan restart.
```

## Restart container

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

Deskripsi tool:

```text
Gunakan tool ini untuk me-restart container Docker.

Sebelum menggunakan tool:
1. pastikan container yang dimaksud benar;
2. periksa status container;
3. baca log jika container bermasalah;
4. minta konfirmasi pengguna sebelum restart.

Setelah restart, laporkan status terbaru container.
```

---

# BATASAN KEAMANAN MVP

API tidak boleh menyediakan:

* endpoint shell command;
* endpoint docker exec;
* endpoint hapus container;
* endpoint hapus image;
* endpoint hapus volume;
* endpoint prune;
* endpoint edit file;
* endpoint reboot host;
* endpoint shutdown host;
* endpoint arbitrary URL;
* endpoint arbitrary Docker Compose path.

Validasi `container_id` agar hanya menerima:

```text
huruf
angka
underscore
tanda hubung
titik
```

Gunakan pola:

```regex
^[a-zA-Z0-9_.-]+$
```

---

# OUTPUT YANG DIHARAPKAN

Hasilkan source code lengkap yang dapat langsung dijalankan.

File wajib:

```text
app/main.py
app/config.py
app/security.py
app/exceptions.py
app/schemas/common.py
app/schemas/host.py
app/schemas/docker.py
app/routes/health.py
app/routes/host.py
app/routes/docker.py
app/services/host_service.py
app/services/docker_service.py
tests/
Dockerfile
docker-compose.yml
pyproject.toml
.env.example
README.md
```

Jangan meninggalkan implementasi utama dalam bentuk:

```text
TODO
pass
NotImplementedError
```

Pastikan aplikasi dapat dijalankan dengan:

```bash
docker compose up -d --build
```

Prioritas implementasi:

1. API berjalan.
2. Autentikasi API key.
3. Host metrics.
4. Daftar container.
5. Detail container.
6. Statistik container.
7. Log container.
8. Start, stop, dan restart container.
9. OpenAPI yang mudah digunakan n8n.
10. Unit testing.

Scope MVP ini sudah cukup untuk skenario seperti:

* “Bagaimana kondisi server sekarang?”
* “Container mana yang menggunakan resource terbesar?”
* “Tampilkan container yang berhenti.”
* “Ambil 100 log terakhir container backend.”
* “Restart container backend setelah dikonfirmasi.”

