"""FastAPI routes for agent/workflow execution (sync and SSE streaming)."""

import json
import logging
import time
from typing import Any, Optional

from agent_framework import AgentResponse, AgentResponseUpdate, WorkflowRunResult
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

logger = logging.getLogger("maf.routes")

router = APIRouter(prefix="/workflow", tags=["workflow"])
SSE_MEDIA_TYPE = "text/event-stream"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _unwrap_response(response: Any) -> Any:
    """Desempacota WorkflowRunResult para obter o AgentRunResponse final.

    Quando o runner é um Workflow (groupchat), ``runner.run()`` retorna um
    ``WorkflowRunResult`` (list-like de WorkflowEvent).  O texto real está
    nos outputs acessíveis via ``get_outputs()``, que retorna uma lista de
    objetos (tipicamente ``AgentResponse``).

    Seleciona o último output que possua ``.text`` preenchido.
    Quando o runner é um Agent (single), ``runner.run()`` já retorna um
    ``AgentRunResponse`` diretamente.
    """
    if isinstance(response, WorkflowRunResult):
        outputs = response.get_outputs()
        if not outputs:
            return response
        best = None
        for out in outputs:
            text = getattr(out, "text", None)
            if text:
                best = out
        return best if best is not None else outputs[0]
    return response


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
    """Extrai o nome do agente que produziu a resposta."""
    author_name = getattr(response, "author_name", None)
    if author_name:
        return author_name

    for message in reversed(getattr(response, "messages", []) or []):
        if getattr(message, "role", None) == "assistant":
            message_author = getattr(message, "author_name", None)
            if message_author:
                return message_author
    return None


def _combine_stream_outputs(raw_response: WorkflowRunResult) -> Any:
    """Combina AgentResponseUpdate (chunks de stream) em um AgentResponse.

    No modo streaming, ``get_outputs()`` retorna uma lista de
    ``AgentResponseUpdate`` em vez de ``AgentResponse``.
    ``AgentResponse.from_updates()`` junta os chunks e reconstrói
    usage_details, author_name, messages, etc.
    """
    outputs = raw_response.get_outputs()
    updates = [o for o in outputs if isinstance(o, AgentResponseUpdate)]
    if updates:
        try:
            return AgentResponse.from_updates(updates)
        except Exception:
            pass
    return _unwrap_response(raw_response)


def _aggregate_usage_from_workflow(workflow_result: WorkflowRunResult) -> dict:
    """Agrega usage de todos os outputs de um WorkflowRunResult."""
    from services.usage_parser import sum_usage, usage_zero

    aggregated = usage_zero()
    for output in workflow_result.get_outputs():
        output_usage = extract_usage(output)
        aggregated = sum_usage(aggregated, output_usage)
    return aggregated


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

        is_workflow = isinstance(raw_response, WorkflowRunResult)
        agent_response = _unwrap_response(raw_response)

        text = clean_text(extract_text(agent_response))
        search_results = extract_search_results(agent_response)
        annotations = build_annotations(search_results)

        if is_workflow:
            usage = _aggregate_usage_from_workflow(raw_response)
        else:
            usage = extract_usage(agent_response)

        elapsed_proc = time.perf_counter() - t1
        logger.info(
            "[/run] pos-processamento em %.3fs — texto=%d chars, search_results=%d, usage=%s",
            elapsed_proc,
            len(text),
            len(search_results),
            usage,
        )

        elapsed_total = time.perf_counter() - t0
        logger.info("[/run] TOTAL %.2fs — thread=%s", elapsed_total, thread_id)

        return WorkflowResponse(
            role="assistant",
            author_name=_extract_author_name(agent_response),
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
        chunks: list[str] = []
        t0 = time.perf_counter()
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

            # Obter resposta final para extrair usage, author e annotations
            final_text = "".join(chunks)
            raw_response = await stream.get_final_response()

            is_workflow = isinstance(raw_response, WorkflowRunResult)

            # No modo stream, os outputs são AgentResponseUpdate (chunks).
            # Combinamos em um AgentResponse para obter usage, author, etc.
            if is_workflow:
                agent_response = _combine_stream_outputs(raw_response)
            else:
                agent_response = _unwrap_response(raw_response)

            search_results = extract_search_results(agent_response)
            annotations_list = build_annotations(search_results)
            usage = extract_usage(agent_response)

            author_name = _extract_author_name(agent_response)

            elapsed = time.perf_counter() - t0
            logger.info(
                "[/run/stream] concluido em %.2fs — %d chunks, %d chars, usage=%s — thread=%s",
                elapsed,
                len(chunks),
                len(final_text),
                usage,
                thread_id,
            )

            # Emit individual SSE events expected by the frontend
            # before the final "done" signal.

            # --- thread_id ---
            yield (
                f"event: thread_id\n"
                f"data: {json.dumps({'thread_id': thread_id}, ensure_ascii=False)}\n\n"
            )

            # --- author ---
            if author_name:
                yield (
                    f"event: author\n"
                    f"data: {json.dumps({'author_name': author_name}, ensure_ascii=False)}\n\n"
                )

            # --- annotations ---
            annotations_objs = _build_annotations(annotations_list)
            if annotations_objs:
                yield (
                    f"event: annotations\n"
                    f"data: {json.dumps({'annotations': [a.model_dump() for a in annotations_objs]}, ensure_ascii=False)}\n\n"
                )

            # --- usage ---
            usage_info = _build_usage_info(usage)
            if usage_info:
                yield (
                    f"event: usage\n"
                    f"data: {json.dumps(usage_info.model_dump(), ensure_ascii=False)}\n\n"
                )

            # --- done (empty payload — all data already sent above) ---
            yield "event: done\ndata: {}\n\n"
        except Exception as exc:  # pylint: disable=broad-exception-caught
            elapsed = time.perf_counter() - t0
            logger.error("Erro no stream apos %.2fs: %s", elapsed, exc, exc_info=True)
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
