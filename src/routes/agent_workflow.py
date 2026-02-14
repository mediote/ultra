"""
Routes for single-agent execution (sync and SSE streaming).
"""

import json
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from src.agent import AgentRuntime
from src.core.auth import require_auth
from src.schemas.schemas import AnnotationInfo, UsageInfo, WorkflowRequest, WorkflowResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflow", tags=["workflow"])
SSE_MEDIA_TYPE = "text/event-stream"


def _build_usage_info(usage_dict: Optional[dict]) -> Optional[UsageInfo]:
    if not usage_dict:
        return None
    input_tokens = int(usage_dict.get("input_token_count", 0) or 0)
    output_tokens = int(usage_dict.get("output_token_count", 0) or 0)
    total_tokens = int(usage_dict.get("total_token_count", 0) or 0)
    if total_tokens == 0:
        total_tokens = input_tokens + output_tokens
    if input_tokens == 0 and output_tokens == 0 and total_tokens == 0:
        return None
    return UsageInfo(
        prompt_tokens=input_tokens,
        completion_tokens=output_tokens,
        total_tokens=total_tokens,
    )


def _build_annotations(annotations: Optional[list[dict]]) -> Optional[list[AnnotationInfo]]:
    if not annotations:
        return None
    return [AnnotationInfo(**item) for item in annotations]


@router.post("/run", response_model=WorkflowResponse)
async def run_workflow(request: WorkflowRequest, auth: dict = require_auth()):
    """
    Executes one synchronous turn of the single-agent runtime.
    """
    try:
        user_id = auth.get("user_id", "unknown")
        thread_id = request.thread_id or f"user_{user_id}"
        runtime = AgentRuntime()
        result = await runtime.run(message=request.message, thread_id=thread_id)

        return WorkflowResponse(
            role=result["role"],
            author_name=result["author_name"],
            text=result["text"],
            thread_id=result["thread_id"],
            usage=_build_usage_info(result.get("usage")),
            annotations=_build_annotations(result.get("annotations")),
            html_content=result.get("html_content"),
        )
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("Erro ao executar workflow: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno ao executar workflow: {exc}",
        ) from exc


@router.post("/run/stream")
async def run_workflow_stream(request: WorkflowRequest, auth: dict = require_auth()):
    """
    Executes one turn and returns SSE events.
    """
    user_id = auth.get("user_id", "unknown")
    thread_id = request.thread_id or f"user_{user_id}"
    runtime = AgentRuntime()

    async def event_generator():
        try:
            async for event in runtime.stream(message=request.message, thread_id=thread_id):
                event_type = event.get("event", "")
                event_data = event.get("data", {})
                yield f"event: {event_type}\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.error("Erro no stream: %s", exc, exc_info=True)
            yield f"event: error\ndata: {json.dumps({'message': str(exc)}, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type=SSE_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
