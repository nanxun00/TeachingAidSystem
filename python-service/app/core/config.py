"""config.py 定义服务版本和应用工厂使用的 Settings。

默认从环境变量及服务根目录的 .env 读取配置，使启动目录不影响配置来源。
系统信息路由使用服务元数据，日志初始化使用经校验的日志级别。
"""

from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_VERSION = "0.1.0"
SERVICE_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """校验服务名称、运行环境、日志级别和预留的 Java 地址。

    应用工厂可接收测试显式构造的实例。无效配置会引发 ValidationError，
    其文本保留字段名和校验原因，隐藏可能含凭据的输入值。
    """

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
    enable_paper_learning_routes: bool = False

    # 平台配置选择模型；业务请求只携带消息或待编码的文本。
    chat_model: str = Field(default="local-chat", min_length=1, pattern=r"\S")
    embedding_model: str = Field(default="local-embedding", min_length=1, pattern=r"\S")
    model_timeout_seconds: float = Field(default=15.0, gt=0, allow_inf_nan=False)

    mineru_api_url: AnyHttpUrl = AnyHttpUrl("https://mineru.net/api")
    mineru_api_key: SecretStr | None = None
    mineru_tier: Literal["flash", "basic", "standard", "advanced"] = "standard"
    mineru_ocr_mode: Literal["auto", "txt", "ocr"] = "auto"
    mineru_include_images: bool = False
    mineru_poll_timeout_seconds: float = Field(
        default=600.0,
        gt=0,
        allow_inf_nan=False,
    )

    # Reserved for the durable Document repository. Keep credentials local.
    database_url: SecretStr | None = None
