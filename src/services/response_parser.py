"""
Processamento de respostas do agente MAF/OpenAI.

Inclui extração de texto, limpeza de artefatos, parsing de search results,
construção de annotations e guardrail de RAG.
"""

import json
import re
from typing import Any, Dict, List

# Regex que captura um ou mais objetos JSON no início do texto.
# O LLM às vezes vaza argumentos de tool-call no output visível.
_JSON_PREFIX_RE = re.compile(
    r"^(\s*\{[^{}]*\}\s*)+",  # one or more {...} blocks
    re.DOTALL,
)


# ---------------------------------------------------------------------------
# Extração e limpeza de texto
# ---------------------------------------------------------------------------


def extract_text(response: Any) -> str:
    """Extrai o texto final de uma resposta MAF, tentando .text e .messages."""
    text = (getattr(response, "text", "") or "").strip()
    if text:
        return text

    chunks: List[str] = []
    for message in getattr(response, "messages", []) or []:
        msg_text = (getattr(message, "text", "") or "").strip()
        if msg_text:
            chunks.append(msg_text)
    return "\n".join(chunks).strip()


def clean_text(text: str) -> str:
    """Remove prefixos JSON vazados (tool-call arguments) do texto do assistente."""
    if not text:
        return text
    cleaned = _JSON_PREFIX_RE.sub("", text).strip()
    # Só usa a versão limpa se sobrou texto significativo.
    return cleaned if cleaned else text


# ---------------------------------------------------------------------------
# Parsing de search results
# ---------------------------------------------------------------------------


def _parse_json_string(value: Any) -> Any:
    """Tenta parsear uma string como JSON (objeto ou array)."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    if not (
        (raw.startswith("{") and raw.endswith("}"))
        or (raw.startswith("[") and raw.endswith("]"))
    ):
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _collect_chunks_from_any(
    value: Any,
    output: List[Dict[str, Any]],
    _depth: int = 0,
    _seen: set | None = None,
) -> None:
    """Coleta chunks de search results recursivamente de qualquer estrutura.

    Protegido contra referências circulares (via *_seen*) e profundidade
    excessiva (via *_depth*).  Limite conservador de 20 níveis.
    """
    _MAX_DEPTH = 20
    if _depth > _MAX_DEPTH or value is None:
        return

    if _seen is None:
        _seen = set()

    obj_id = id(value)
    if not isinstance(value, (str, int, float, bool)):
        if obj_id in _seen:
            return
        _seen.add(obj_id)

    parsed = _parse_json_string(value)
    if parsed is not None:
        _collect_chunks_from_any(parsed, output, _depth + 1, _seen)
        return

    if isinstance(value, dict):
        title = (
            (value.get("title") or "").strip() if isinstance(value.get("title"), str) else ""
        )
        content = value.get("content")
        chunk = value.get("chunk")
        text = content if isinstance(content, str) else chunk if isinstance(chunk, str) else None
        if title and text:
            output.append({"title": title, "content": text.strip()})

        for nested_value in value.values():
            _collect_chunks_from_any(nested_value, output, _depth + 1, _seen)
        return

    if isinstance(value, list):
        for item in value:
            _collect_chunks_from_any(item, output, _depth + 1, _seen)
        return

    if hasattr(value, "model_dump"):
        try:
            _collect_chunks_from_any(value.model_dump(), output, _depth + 1, _seen)
        except Exception:
            pass
        return

    if hasattr(value, "__dict__"):
        try:
            _collect_chunks_from_any(dict(value.__dict__), output, _depth + 1, _seen)
        except Exception:
            pass


def extract_search_results(response: Any) -> List[Dict[str, Any]]:
    """Extrai search results de uma resposta MAF completa."""
    chunks: List[Dict[str, Any]] = []
    _collect_chunks_from_any(response, chunks)
    return chunks


def merge_search_results(
    primary: List[Dict[str, Any]], secondary: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Mescla duas listas de search results removendo duplicatas por (title, content)."""
    merged: List[Dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in [*(primary or []), *(secondary or [])]:
        title = (item.get("title") or "").strip()
        content = (item.get("content") or "").strip()
        if not title or not content:
            continue
        key = (title, content)
        if key in seen:
            continue
        seen.add(key)
        merged.append({"title": title, "content": content})
    return merged


# ---------------------------------------------------------------------------
# RAG guardrail
# ---------------------------------------------------------------------------


def requires_rag_guardrail(tools: List[Any]) -> bool:
    """Verifica se alguma tool é de RAG (nome começa com 'rag')."""
    for tool_fn in tools or []:
        tool_name = (
            getattr(tool_fn, "__name__", "")
            or getattr(tool_fn, "name", "")
            or str(tool_fn)
        ).lower()
        if tool_name.startswith("rag"):
            return True
    return False


# ---------------------------------------------------------------------------
# Annotations (citações)
# ---------------------------------------------------------------------------


def build_annotations(search_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Constrói lista de annotations (file_citation) a partir dos search results."""
    annotations: List[Dict[str, Any]] = []
    seen_titles: set[str] = set()
    for item in search_results:
        title = (item.get("title") or "").strip()
        if not title or title in seen_titles:
            continue
        seen_titles.add(title)
        content_text = (item.get("content") or "").strip()
        snippet = content_text[:200] + "..." if len(content_text) > 200 else content_text
        annotations.append(
            {
                "type": "file_citation",
                "title": title,
                "url": None,
                "file_id": None,
                "snippet": snippet,
                "start_index": None,
                "end_index": None,
            }
        )
    return annotations
