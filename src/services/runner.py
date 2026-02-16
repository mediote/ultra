"""Servico principal de execucao e normalizacao de respostas (sync e stream)."""

from dataclasses import dataclass
from typing import Any, AsyncGenerator, Optional

from agent_framework import AgentResponse, AgentResponseUpdate, WorkflowRunResult

from services.response_parser import (
    build_annotations,
    clean_text,
    extract_search_results,
    extract_text,
)
from services.token_usage import extract_usage, sum_usage, usage_zero


@dataclass
class RunResult:
    """Resultado normalizado de uma execucao do runner."""

    text: str
    author_name: Optional[str]
    usage: dict
    annotations: list[dict]


def _unwrap_response(response: Any) -> Any:
    """Desempacota WorkflowRunResult para obter o output final mais relevante."""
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


def _extract_text_from_event(event: Any) -> str:
    """Extrai chunks de texto dos eventos de stream."""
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
    """Combina AgentResponseUpdate em AgentResponse para recuperar metadados."""
    outputs = raw_response.get_outputs()
    updates = [item for item in outputs if isinstance(item, AgentResponseUpdate)]
    if updates:
        try:
            return AgentResponse.from_updates(updates)
        except Exception:
            pass
    return _unwrap_response(raw_response)


def _aggregate_usage_from_workflow(workflow_result: WorkflowRunResult) -> dict:
    """Agrega usage de todos os outputs de um WorkflowRunResult."""
    aggregated = usage_zero()
    for output in workflow_result.get_outputs():
        output_usage = extract_usage(output)
        aggregated = sum_usage(aggregated, output_usage)
    return aggregated


def _usage_to_public_payload(usage_dict: Optional[dict]) -> Optional[dict]:
    """Converte usage interno para payload publico esperado pelo frontend."""
    if not usage_dict:
        return None
    input_tokens = int(usage_dict.get("input_token_count", 0) or 0)
    output_tokens = int(usage_dict.get("output_token_count", 0) or 0)
    total_tokens = int(usage_dict.get("total_token_count", 0) or 0)
    if total_tokens == 0:
        total_tokens = input_tokens + output_tokens
    if input_tokens == 0 and output_tokens == 0 and total_tokens == 0:
        return None
    return {
        "prompt_tokens": input_tokens,
        "completion_tokens": output_tokens,
        "total_tokens": total_tokens,
    }


def process_sync_response(raw_response: Any) -> RunResult:
    """Processa a resposta sync do runner e retorna resultado normalizado."""
    is_workflow = isinstance(raw_response, WorkflowRunResult)
    agent_response = _unwrap_response(raw_response)

    text = clean_text(extract_text(agent_response))
    search_results = extract_search_results(agent_response)
    annotations = build_annotations(search_results)

    if is_workflow:
        usage = _aggregate_usage_from_workflow(raw_response)
    else:
        usage = extract_usage(agent_response)

    return RunResult(
        text=text,
        author_name=_extract_author_name(agent_response),
        usage=usage,
        annotations=annotations,
    )


async def process_stream(
    runner: Any,
    message: str,
    thread_id: str,
) -> AsyncGenerator[dict[str, Any], None]:
    """Processa stream do runner e produz eventos normalizados para SSE."""
    chunks: list[str] = []

    try:
        stream = runner.run(message, stream=True)
        async for event in stream:
            text_chunk = _extract_text_from_event(event)
            if not text_chunk:
                continue
            chunks.append(text_chunk)
            yield {"type": "chunk", "data": {"text": text_chunk}}

        raw_response = await stream.get_final_response()
        is_workflow = isinstance(raw_response, WorkflowRunResult)

        if is_workflow:
            agent_response = _combine_stream_outputs(raw_response)
        else:
            agent_response = _unwrap_response(raw_response)

        search_results = extract_search_results(agent_response)
        annotations = build_annotations(search_results)
        usage = extract_usage(agent_response)
        author_name = _extract_author_name(agent_response)

        yield {"type": "thread_id", "data": {"thread_id": thread_id}}
        if author_name:
            yield {"type": "author", "data": {"author_name": author_name}}
        if annotations:
            yield {"type": "annotations", "data": {"annotations": annotations}}

        usage_payload = _usage_to_public_payload(usage)
        if usage_payload:
            yield {"type": "usage", "data": usage_payload}

        yield {"type": "done", "data": {}}
    except Exception as exc:  # pylint: disable=broad-exception-caught
        yield {"type": "error", "data": {"message": str(exc)}}
        yield {"type": "done", "data": {}}
