"""FastAPI routes for agent/workflow execution (sync and SSE streaming)."""

import json
import logging
from typing import Any, Optional

from agent_framework import AgentResponseUpdate
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from core.auth import require_auth
from schemas.schemas import AnnotationInfo, UsageInfo, WorkflowRequest, WorkflowResponse
from services.response_processor import (
    build_annotations,
    clean_text,
    extract_search_results,
    extract_text,
)
from services.usage_parser import extract_usage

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


def _build_annotations(
    annotations: Optional[list[dict]],
) -> Optional[list[AnnotationInfo]]:
    if not annotations:
        return None
    return [AnnotationInfo(**item) for item in annotations]


def _extract_text_from_event(event: Any) -> str:
    """Extract text chunks from stream events."""
    if isinstance(event, AgentResponseUpdate):
        return event.text or ""

    if getattr(event, "type", None) == "output":
        data = getattr(event, "data", None)
        if isinstance(data, AgentResponseUpdate):
            return data.text or ""

    return ""


def _extract_author_name(response: Any) -> Optional[str]:
    author_name = getattr(response, "author_name", None)
    if author_name:
        return author_name

    for message in reversed(getattr(response, "messages", []) or []):
        if getattr(message, "role", None) == "assistant":
            message_author = getattr(message, "author_name", None)
            if message_author:
                return message_author
    return None


@router.post("/run", response_model=WorkflowResponse)
async def run_workflow(
    payload: WorkflowRequest,
    request: Request,
    auth: dict = require_auth(),
):
    """Executes one synchronous turn using the loaded app runner."""
    try:
        runner = request.app.state.runner
        user_id = auth.get("user_id", "unknown")
        thread_id = payload.thread_id or f"user_{user_id}"

        response = await runner.run(payload.message)
        text = clean_text(extract_text(response))
        usage = extract_usage(response)
        search_results = extract_search_results(response)
        annotations = build_annotations(search_results)

        return WorkflowResponse(
            role="assistant",
            author_name=_extract_author_name(response),
            text=text,
            thread_id=thread_id,
            usage=_build_usage_info(usage),
            annotations=_build_annotations(annotations),
            html_content=None,
        )
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("Erro ao executar workflow: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno ao executar workflow: {exc}",
        ) from exc


@router.post("/run/stream")
async def run_workflow_stream(
    payload: WorkflowRequest,
    request: Request,
    auth: dict = require_auth(),
):
    """Executes one turn and returns SSE token stream."""
    user_id = auth.get("user_id", "unknown")
    thread_id = payload.thread_id or f"user_{user_id}"
    runner = request.app.state.runner

    async def event_generator():
        chunks: list[str] = []
        try:
            stream = runner.run(payload.message, stream=True)
            async for event in stream:
                text_chunk = _extract_text_from_event(event)
                if not text_chunk:
                    continue
                chunks.append(text_chunk)
                yield (
                    f"event: chunk\n"
                    f"data: {json.dumps({'text': text_chunk}, ensure_ascii=False)}\n\n"
                )

            final_text = "".join(chunks)
            yield (
                f"event: done\n"
                f"data: {json.dumps({'thread_id': thread_id, 'text': final_text}, ensure_ascii=False)}\n\n"
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.error("Erro no stream: %s", exc, exc_info=True)
            yield (
                f"event: error\n"
                f"data: {json.dumps({'message': str(exc)}, ensure_ascii=False)}\n\n"
            )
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
