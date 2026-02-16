"""FastAPI routes for agent/workflow execution (sync and SSE streaming)."""

import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from core.auth import require_auth
from schemas.workflow import AnnotationInfo, UsageInfo, WorkflowRequest, WorkflowResponse
from services.runner import process_stream, process_sync_response

logger = logging.getLogger("maf.routes")

router = APIRouter(prefix="/workflow", tags=["workflow"])
SSE_MEDIA_TYPE = "text/event-stream"


# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# POST /workflow/run  (sync)
# ---------------------------------------------------------------------------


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

        msg_preview = payload.message[:80] + ("..." if len(payload.message) > 80 else "")
        logger.info("[/run] thread=%s msg=%r", thread_id, msg_preview)

        t0 = time.perf_counter()
        raw_response = await runner.run(payload.message)
        elapsed_run = time.perf_counter() - t0
        logger.info("[/run] runner.run concluido em %.2fs", elapsed_run)

        t1 = time.perf_counter()
        result = process_sync_response(raw_response)

        elapsed_proc = time.perf_counter() - t1
        logger.info(
            "[/run] pos-processamento em %.3fs — texto=%d chars, search_results=%d, usage=%s",
            elapsed_proc,
            len(result.text),
            len(result.annotations),
            result.usage,
        )

        elapsed_total = time.perf_counter() - t0
        logger.info("[/run] TOTAL %.2fs — thread=%s", elapsed_total, thread_id)

        return WorkflowResponse(
            role="assistant",
            author_name=result.author_name,
            text=result.text,
            thread_id=thread_id,
            usage=_build_usage_info(result.usage),
            annotations=_build_annotations(result.annotations),
            html_content=None,
        )
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("Erro ao executar workflow: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno ao executar workflow: {exc}",
        ) from exc


# ---------------------------------------------------------------------------
# POST /workflow/run/stream  (SSE)
# ---------------------------------------------------------------------------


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

    msg_preview = payload.message[:80] + ("..." if len(payload.message) > 80 else "")
    logger.info("[/run/stream] thread=%s msg=%r", thread_id, msg_preview)

    async def event_generator():
        t0 = time.perf_counter()
        chunk_count = 0
        total_chars = 0
        usage_payload: Optional[dict] = None

        async for stream_event in process_stream(runner, payload.message, thread_id):
            event_type = str(stream_event.get("type", "error"))
            data = stream_event.get("data", {})
            if not isinstance(data, dict):
                data = {}

            if event_type == "chunk":
                text = str(data.get("text", ""))
                chunk_count += 1
                total_chars += len(text)
            elif event_type == "usage":
                usage_payload = data
            elif event_type == "done":
                elapsed = time.perf_counter() - t0
                logger.info(
                    "[/run/stream] concluido em %.2fs — %d chunks, %d chars, usage=%s — thread=%s",
                    elapsed,
                    chunk_count,
                    total_chars,
                    usage_payload,
                    thread_id,
                )
            elif event_type == "error":
                elapsed = time.perf_counter() - t0
                logger.error(
                    "Erro no stream apos %.2fs: %s",
                    elapsed,
                    data.get("message", "erro desconhecido"),
                )

            yield (
                f"event: {event_type}\n"
                f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            )

    return StreamingResponse(
        event_generator(),
        media_type=SSE_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
