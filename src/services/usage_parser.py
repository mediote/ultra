"""
Parsing de token usage a partir de respostas MAF/OpenAI.

Suporta múltiplos formatos de resposta (aninhados, flat, Pydantic models)
e normaliza para um dict padrão com input/output/total_token_count.
"""

from typing import Any, Dict, List


def usage_zero() -> Dict[str, int]:
    """Retorna um dict de usage zerado."""
    return {"input_token_count": 0, "output_token_count": 0, "total_token_count": 0}


def _to_plain_dict(value: Any) -> Dict[str, Any]:
    """Converte qualquer objeto para dict plain, tentando model_dump e __dict__."""
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        try:
            dumped = value.model_dump()
            if isinstance(dumped, dict):
                return dumped
        except Exception:
            pass
    if hasattr(value, "__dict__"):
        try:
            return dict(value.__dict__)
        except Exception:
            pass
    return {}


def _read_int(value: Any) -> int:
    """Converte valor para int de forma segura."""
    try:
        return int(value or 0)
    except Exception:
        return 0


def _get_first_int(source: Any, keys: List[str]) -> int:
    """Retorna o primeiro valor inteiro encontrado dentre as chaves fornecidas."""
    source_dict = _to_plain_dict(source)
    for key in keys:
        if key in source_dict:
            value = _read_int(source_dict.get(key))
            if value:
                return value
        value = _read_int(getattr(source, key, 0))
        if value:
            return value
    return 0


def _usage_as_dict(
    usage_obj: Any,
    _seen: set | None = None,
) -> Dict[str, int]:
    """Normaliza um objeto de usage para o formato padrão.

    Protegido contra referências circulares via *_seen*.
    """
    if not usage_obj:
        return usage_zero()

    if _seen is None:
        _seen = set()

    obj_id = id(usage_obj)
    if not isinstance(usage_obj, (dict, str, int, float, bool)):
        if obj_id in _seen:
            return usage_zero()
        _seen.add(obj_id)

    input_tokens = _get_first_int(
        usage_obj,
        ["input_token_count", "input_tokens", "prompt_token_count", "prompt_tokens"],
    )
    output_tokens = _get_first_int(
        usage_obj,
        ["output_token_count", "output_tokens", "completion_token_count", "completion_tokens"],
    )
    total_tokens = _get_first_int(
        usage_obj,
        ["total_token_count", "total_tokens"],
    )

    # Common nested shapes in MAF/OpenAI payloads.
    usage_dict = _to_plain_dict(usage_obj)
    nested_candidates = [
        usage_dict.get("usage"),
        usage_dict.get("token_usage"),
        usage_dict.get("value"),
        usage_dict.get("details"),
        getattr(usage_obj, "usage", None),
        getattr(usage_obj, "token_usage", None),
        getattr(usage_obj, "value", None),
        getattr(usage_obj, "details", None),
    ]
    for candidate in nested_candidates:
        if not candidate:
            continue
        nested = _usage_as_dict(candidate, _seen)
        input_tokens = input_tokens or nested["input_token_count"]
        output_tokens = output_tokens or nested["output_token_count"]
        total_tokens = total_tokens or nested["total_token_count"]

    if total_tokens == 0:
        total_tokens = input_tokens + output_tokens

    return {
        "input_token_count": input_tokens,
        "output_token_count": output_tokens,
        "total_token_count": total_tokens,
    }


def sum_usage(base: Dict[str, int], increment: Dict[str, int]) -> Dict[str, int]:
    """Soma dois dicts de usage."""
    return {
        "input_token_count": base["input_token_count"] + increment["input_token_count"],
        "output_token_count": base["output_token_count"] + increment["output_token_count"],
        "total_token_count": base["total_token_count"] + increment["total_token_count"],
    }


def extract_usage(response: Any) -> Dict[str, int]:
    """
    Extrai informações de usage de uma resposta MAF/OpenAI.

    Tenta múltiplas estratégias: usage_details, top-level, messages aninhados.
    """
    # MAF AgentResponse exposes usage_details as a plain dict
    usage_details = getattr(response, "usage_details", None)
    if isinstance(usage_details, dict):
        parsed = _usage_as_dict(usage_details)
        if parsed["total_token_count"] > 0:
            return parsed

    aggregated = usage_zero()

    top_level = _usage_as_dict(response)
    if top_level["total_token_count"] > 0:
        return top_level

    response_usage = _usage_as_dict(getattr(response, "usage", None))
    aggregated = sum_usage(aggregated, response_usage)

    for message in getattr(response, "messages", []) or []:
        msg_usage = _usage_as_dict(getattr(message, "usage", None))
        aggregated = sum_usage(aggregated, msg_usage)

        for content in getattr(message, "contents", []) or []:
            content_usage = _usage_as_dict(content)
            aggregated = sum_usage(aggregated, content_usage)

    if aggregated["total_token_count"] == 0:
        aggregated["total_token_count"] = (
            aggregated["input_token_count"] + aggregated["output_token_count"]
        )
    return aggregated
