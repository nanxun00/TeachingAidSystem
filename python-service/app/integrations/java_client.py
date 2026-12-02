"""面向 Service 的只读 Java 接口，HTTP 路径与委托凭据待双方确认。"""

from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceRef


class JavaClient(Protocol):
    async def get_resource(self, resource_id: str, principal: VerifiedUserContext) -> ResourceRef:
        """读取已授权资源元数据。调用入口须先核对目标操作与当前资源授权。"""
        ...
