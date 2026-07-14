from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="devops-agent-api", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_timezone: str = Field(default="Asia/Jakarta", alias="APP_TIMEZONE")
    devops_api_key: str = Field(default="change-this-key", alias="DEVOPS_API_KEY")
    docker_host: str = Field(default="unix:///var/run/docker.sock", alias="DOCKER_HOST")
    default_log_tail: int = Field(default=100, alias="DEFAULT_LOG_TAIL")
    max_log_tail: int = Field(default=500, alias="MAX_LOG_TAIL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
