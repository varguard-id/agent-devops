from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.config import get_settings
from app.exceptions import AppError, app_error_handler, unhandled_exception_handler, validation_exception_handler
from app.routes.docker import router as docker_router
from app.routes.health import protected_router as tools_router
from app.routes.health import public_router as health_router
from app.routes.host import router as host_router


settings = get_settings()

app = FastAPI(
    title="DevOps Agent API",
    version=settings.app_version,
    description=(
        "Minimal REST API for Linux host monitoring and Docker operations, "
        "designed for n8n HTTP Request or AI Agent tools."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(health_router)
app.include_router(tools_router)
app.include_router(host_router)
app.include_router(docker_router)
