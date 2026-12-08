"""B 模块（课程知识图谱）对外错误类型。

模块内部不修改 `app/core/exceptions.py`，调用方按这里的分支处理业务失败。
错误文本只描述失败的语义，不回显请求正文或用户输入。
"""

from collections.abc import Mapping


class KnowledgeGraphError(Exception):
    """知识图谱模块错误的基类。"""


class GraphValidationError(KnowledgeGraphError):
    """输入不满足契约，例如关系类型未知、端点跨课程或命令字段组合非法。"""


class GraphNotFoundError(KnowledgeGraphError):
    """课程、知识点或关系不存在。"""

    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(f"{resource} not found: {resource_id}")
        self.resource = resource
        self.resource_id = resource_id


class GraphConflictError(KnowledgeGraphError):
    """当前图谱状态不允许该操作，例如合并到已废弃节点、拆分后无可迁移关系。"""

    def __init__(self, message: str, context: Mapping[str, str] | None = None) -> None:
        super().__init__(message)
        self.context = dict(context or {})


class GraphModelError(KnowledgeGraphError):
    """结构化抽取模型调用失败。异常链保留原始类型，不回显模型输入。"""


class GraphVersionConflictError(GraphConflictError):
    """调用方基于过期版本提交修订。"""

    def __init__(self, expected: str, actual: str) -> None:
        super().__init__(
            f"graph version mismatch: expected {expected}, actual {actual}",
            {"expectedVersion": expected, "actualVersion": actual},
        )
