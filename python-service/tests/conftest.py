"""在 pytest 收集测试前隔离服务配置，因为导入 ASGI 入口时就会创建默认应用。"""

import os

import pytest

from app.core.config import Settings


def pytest_configure(config: pytest.Config) -> None:
    """屏蔽宿主的服务变量和默认 .env，允许用例显式提供测试配置。"""
    patch = pytest.MonkeyPatch()
    config.add_cleanup(patch.undo)
    for name in tuple(os.environ):
        if name.lower() in Settings.model_fields:
            patch.delenv(name)
    patch.setitem(Settings.model_config, "env_file", None)
