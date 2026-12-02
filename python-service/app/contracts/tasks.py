"""任务与事件的数据交换格式。状态迁移、投递和重放由后续运行时负责。"""

from typing import Annotated, Literal, Self

from pydantic import Field, StrictInt, model_validator

from app.contracts.common import (
    Contract, Identifier, NonNegativeInt, PositiveInt, PublicError, UTCTimestamp,
)
from app.contracts.resources import ResourceRef


type TaskStatus = Literal[
    "PENDING", "QUEUED", "RUNNING", "WAITING_APPROVAL", "SUCCEEDED", "FAILED", "CANCELLED",
]
type Progress = Annotated[StrictInt, Field(ge=0, le=100)]


# 受理回执提供查询任务与订阅事件的地址；任务的实际进度由 AITask 描述。
class TaskAccepted(Contract):
    task_id: Identifier
    status: TaskStatus
    status_url: str
    events_url: str


class AITask(Contract):
    task_id: Identifier
    task_type: str
    status: TaskStatus
    owner_user_id: Identifier
    tenant_id: Identifier | None = None
    resource_ref: ResourceRef | None = None
    idempotency_key: Identifier
    attempt: NonNegativeInt
    max_attempts: PositiveInt
    # 无法估算进度时可填 None，0 表示已知进度为零。
    progress: Progress | None = None
    current_stage: str | None = None
    result_ref: str | None = None
    error: PublicError | None = None
    created_at: UTCTimestamp
    updated_at: UTCTimestamp
    started_at: UTCTimestamp | None = None
    finished_at: UTCTimestamp | None = None


class EmptyPayload(Contract):
    """阶段、进度和可公开消息已在事件顶层表达。"""


class DeltaPayload(Contract):
    text: str


class FinalPayload(Contract):
    result_ref: str | None


class TaskEvent(Contract):
    event_id: Identifier
    task_id: Identifier
    event_type: Literal[
        "TASK_CREATED", "READY", "PROGRESS", "DELTA", "WAITING_APPROVAL", "FINAL", "ERROR", "CLOSE",
    ]
    # 消费者按同一任务的 sequence 排列事件；不同任务之间的序号各自独立。
    sequence: NonNegativeInt
    occurred_at: UTCTimestamp
    stage: str | None = None
    progress: Progress | None = None
    message: str | None = None
    payload: EmptyPayload | DeltaPayload | FinalPayload | PublicError

    @model_validator(mode="after")
    def check_payload(self) -> Self:
        # 联合类型只验证 payload 的形状，这里再核对它与 event_type 的对应关系。
        expected = {"DELTA": DeltaPayload, "FINAL": FinalPayload, "ERROR": PublicError}
        if not isinstance(self.payload, expected.get(self.event_type, EmptyPayload)):
            raise ValueError("payload does not match eventType")
        return self
