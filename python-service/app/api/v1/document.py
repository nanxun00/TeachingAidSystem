"""Provisional Document task HTTP adapter."""

import asyncio
from typing import Annotated

from fastapi import Depends, Header, Path, Request
from fastapi.responses import StreamingResponse

from app.api.dependencies import (
    get_document_principal,
    get_document_service,
)
from app.api.responses import platform_router, success
from app.contracts.common import Envelope
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceRef
from app.contracts.tasks import AITask, TaskAccepted
from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


router = platform_router()


@router.post(
    "/api/v1/internal/resources/{resourceId}/ingestion-tasks",
    response_model=Envelope[TaskAccepted],
    status_code=202,
    responses={
        202: {
            "headers": {
                "X-Request-ID": {"schema": {"type": "string"}}
            }
        }
    },
    tags=["document"],
)
async def submit_document_ingestion(
    resource_id: Annotated[str, Path(alias="resourceId")],
    resource: ResourceRef,
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1),
    ],
    principal: Annotated[
        VerifiedUserContext,
        Depends(get_document_principal),
    ],
    service: Annotated[
        DocumentApplicationService,
        Depends(get_document_service),
    ],
) -> Envelope[TaskAccepted]:
    if resource.resource_id != resource_id:
        raise ValidationError(
            "resourceId path and body must identify the same resource"
        )
    accepted = await service.submit_ingestion(
        resource,
        principal,
        idempotency_key=idempotency_key,
    )
    return success(accepted)


@router.get(
    "/api/v1/internal/tasks/{taskId}",
    response_model=Envelope[AITask],
    responses={
        200: {
            "headers": {
                "X-Request-ID": {"schema": {"type": "string"}}
            }
        }
    },
    tags=["document"],
)
async def get_document_task(
    task_id: Annotated[str, Path(alias="taskId")],
    principal: Annotated[
        VerifiedUserContext,
        Depends(get_document_principal),
    ],
    service: Annotated[
        DocumentApplicationService,
        Depends(get_document_service),
    ],
) -> Envelope[AITask]:
    task = await service.get_ingestion_task(
        task_id,
        principal=principal,
    )
    return success(task)


@router.get(
    "/api/v1/internal/tasks/{taskId}/events",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/event-stream": {}},
            "headers": {
                "X-Request-ID": {"schema": {"type": "string"}}
            },
        }
    },
    tags=["document"],
)
async def stream_document_task_events(
    request: Request,
    task_id: Annotated[str, Path(alias="taskId")],
    principal: Annotated[
        VerifiedUserContext,
        Depends(get_document_principal),
    ],
    service: Annotated[
        DocumentApplicationService,
        Depends(get_document_service),
    ],
    last_event_id: Annotated[
        str | None,
        Header(alias="Last-Event-ID"),
    ] = None,
) -> StreamingResponse:
    # 在开始流式响应前完成授权，使 401/403/404 仍走统一错误体。
    await service.get_ingestion_task(task_id, principal=principal)
    initial_events = await service.list_ingestion_events(
        task_id,
        principal=principal,
        after_event_id=last_event_id,
    )

    async def event_stream():
        after_event_id = last_event_id
        buffered_events = initial_events
        poll_seconds = getattr(
            request.app.state,
            "document_event_poll_seconds",
            1.0,
        )
        while True:
            if buffered_events:
                events = buffered_events
                buffered_events = []
            else:
                events = await service.list_ingestion_events(
                    task_id,
                    principal=principal,
                    after_event_id=after_event_id,
                )
            for event in events:
                after_event_id = event.event_id
                yield (
                    f"id: {event.event_id}\n"
                    f"event: {event.event_type}\n"
                    f"data: {event.model_dump_json(by_alias=True)}\n\n"
                )
            task = await service.get_ingestion_task(
                task_id,
                principal=principal,
            )
            if task.status in {"SUCCEEDED", "FAILED", "CANCELLED"}:
                break
            if await request.is_disconnected():
                break
            await asyncio.sleep(poll_seconds)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
