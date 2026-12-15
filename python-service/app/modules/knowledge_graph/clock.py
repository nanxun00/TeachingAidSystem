"""时间源。

服务与工作流通过注入的时钟取时间，测试可固定时间以核对版本和修订顺序，
业务代码不在 import 时读取系统时间。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

type Clock = Callable[[], datetime]


def utc_now() -> datetime:
    """返回带时区的当前 UTC 时间。"""
    return datetime.now(UTC)
