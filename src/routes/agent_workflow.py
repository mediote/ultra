"""FastAPI routes for agent/workflow execution (sync and SSE streaming)."""

import json
import logging
from typing import Any, Optional

from agent_framework import AgentResponseUpdate
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

from core.auth import require_auth
from schemas.schemas import AnnotationInfo, UsageInfo, WorkflowRequest, WorkflowResponse
from services.agents.agent import FLOWS_DIR, load_agents
from services.response_processor import (
    build_annotations,
    clean_text,
    extract_search_results,
    extract_text,
)
from services.usage_parser import extract_usage
from services.workflows.group_chat_workflow import build_workflow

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


def _build_runner(config_path: str):
    agents, workflow_config = load_agents(config_path=config_path)
    workflow_type = workflow_config.get("type", "groupchat").lower()
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    if workflow_type == "single":
        runner = agents[start_name]
    elif workflow_type == "groupchat":
        runner = build_workflow(config_path=config_path)
    else:
        raise ValueError(f"workflow.type '{workflow_type}' nao suportado")

    return runner, workflow_config


def _resolve_config_name(
    request: Request,
    payload_config: Optional[str],
    query_config: Optional[str],
) -> str:
    config_name = (query_config or payload_config or "").strip()
    if config_name:
        return config_name
    return getattr(request.app.state, "config_path", "group_chat_workflow.yaml")


def _get_runner_for_config(request: Request, config_name: str):
    default_config = getattr(request.app.state, "config_path", "")
    if config_name == default_config and hasattr(request.app.state, "runner"):
        workflow_config = getattr(request.app.state, "workflow_config", {})
        return request.app.state.runner, workflow_config

    cache = getattr(request.app.state, "runner_cache", None)
    if cache is None:
        cache = {}
        request.app.state.runner_cache = cache

    if config_name not in cache:
        cache[config_name] = _build_runner(config_path=config_name)

    return cache[config_name]


@router.get("/configs")
async def list_configs(auth: dict = require_auth()):
    """Lista arquivos de configuracao disponiveis em src/flows."""
    _ = auth
    if not FLOWS_DIR.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Diretorio de configuracoes nao encontrado: {FLOWS_DIR}",
        )

    configs = sorted(path.name for path in FLOWS_DIR.glob("*.yaml"))
    return {"configs": configs}


@router.post("/run", response_model=WorkflowResponse)
async def run_workflow(
    payload: WorkflowRequest,
    request: Request,
    config: Optional[str] = Query(default=None, description="Arquivo .yaml em src/flows"),
    auth: dict = require_auth(),
):
    """Executes one synchronous turn using the loaded app runner."""
    try:
        config_name = _resolve_config_name(
            request=request,
            payload_config=payload.config,
            query_config=config,
        )
        runner, _workflow_config = _get_runner_for_config(request, config_name)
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
    config: Optional[str] = Query(default=None, description="Arquivo .yaml em src/flows"),
    auth: dict = require_auth(),
):
    """Executes one turn and returns SSE token stream."""
    user_id = auth.get("user_id", "unknown")
    thread_id = payload.thread_id or f"user_{user_id}"
    config_name = _resolve_config_name(
        request=request,
        payload_config=payload.config,
        query_config=config,
    )
    runner, _workflow_config = _get_runner_for_config(request, config_name)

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
