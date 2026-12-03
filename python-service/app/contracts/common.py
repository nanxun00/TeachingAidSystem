"""平台 JSON 契约。系统探针与 Java 五路使用各自已有的传输模型。"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StrictInt,
    field_validator,
)
from pydantic.alias_generators import to_camel


def _timestamp_input(value: object) -> object:
    if isinstance(value, datetime) or (isinstance(value, str) and "T" in value):
        return value
    raise ValueError("expected an ISO 8601 datetime with timezone")


# 先限定输入形式，再检查时区并换算到 UTC；这样裸数字不会被当作 Unix 时间戳。
type UTCTimestamp = Annotated[
    AwareDatetime, BeforeValidator(_timestamp_input), AfterValidator(lambda dt: dt.astimezone(UTC))
]
type Identifier = Annotated[str, Field(min_length=1)]
type NonNegativeInt = Annotated[StrictInt, Field(ge=0)]
type PositiveInt = Annotated[StrictInt, Field(ge=1)]


class Contract(BaseModel):
    # Python 调用方可以用 snake_case 构造对象，序列化给下游时统一采用 camelCase。
    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, serialize_by_alias=True,
        extra="forbid", hide_input_in_errors=True, allow_inf_nan=False,
    )


class ErrorCode(StrEnum):
    HTTP_ERROR = "HTTP_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    CONFLICT = "CONFLICT"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    TASK_NOT_CANCELLABLE = "TASK_NOT_CANCELLABLE"
    CONSTRAINT_UNSATISFIED = "CONSTRAINT_UNSATISFIED"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Envelope[T](Contract):
    code: Literal["SUCCESS"]
    message: str
    data: T | None
    request_id: Identifier

    @field_validator("data", mode="before")
    @classmethod
    def object_or_null(cls, value: object) -> object:
        if value is None or isinstance(value, (dict, BaseModel)):
            return value
        raise ValueError("data must be an object or null")


class ErrorDetail(Contract):
    field: str
    reason: str


class PublicError(Contract):
    code: ErrorCode
    message: str


class ErrorEnvelope(PublicError):
    data: None
    request_id: Identifier
    details: list[ErrorDetail] | None = None


class Page[T](Contract):
    items: list[T]
    page: PositiveInt
    page_size: PositiveInt
    # 总数未知时显式传 null。调用方用 has_next 判断能否继续翻页。
    total: NonNegativeInt | None
    has_next: bool
