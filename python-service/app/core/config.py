"""声明服务版本和启动配置，将本地 .env 固定在服务目录以支持不同启动位置。"""

from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_VERSION = "0.1.0"
SERVICE_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """启动时校验环境和日志级别。Java 地址仅预留给后续集成。"""

    model_config = SettingsConfigDict(
        env_file=SERVICE_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="TeachingAidSystem Python AI Service", min_length=1)
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    java_service_url: AnyHttpUrl = AnyHttpUrl("http://localhost:8080")
