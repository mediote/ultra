"""
Azure AI Search helpers for the single-agent runtime.
"""

import logging
from contextvars import ContextVar
from typing import Any, Dict, List, Optional

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from src.core.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_collected_search_results: ContextVar[List[Dict[str, Any]]] = ContextVar(
    "_collected_search_results", default=[]
)

INDEX_BY_TOOL_NAME: Dict[str, str] = {
    "ragssma": "ragssma",
    "ragsustentabilidade": "ragsustentabilidade",
    "ragjuridico": "ragjuridico",
    "raggmo": "raggmo",
}


def clear_search_results() -> None:
    """Clears collected search results for the current request context."""
    _collected_search_results.set([])


def get_collected_search_results() -> List[Dict[str, Any]]:
    """Returns collected search results for citation building."""
    return _collected_search_results.get([])


def _get_search_client(index_name: str) -> SearchClient:
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=index_name,
        credential=AzureKeyCredential(settings.azure_search_api_key),
    )


def search_index(query: str, index_name: str, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Searches a specific Azure AI Search index and returns normalized chunks.
    """
    if top_k is None:
        top_k = settings.azure_search_top_k

    client = _get_search_client(index_name)
    response = client.search(
        search_text=query,
        top=top_k,
        select=["title", "chunk", "chunk_id", "parent_id"],
    )

    results: List[Dict[str, Any]] = []
    for doc in response:
        chunk = (doc.get("chunk") or "").strip()
        if not chunk:
            continue
        results.append({"title": doc.get("title"), "content": chunk})

    collected = _collected_search_results.get([])
    collected.extend(results)
    _collected_search_results.set(collected)

    logger.info(
        "[SEARCH] index=%s results=%s query=%s",
        index_name,
        len(results),
        query[:60],
    )
    return results


def run_search_tool(tool_name: str, query: str, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    Runs a named RAG tool by mapping it to the configured Azure Search index.
    """
    index_name = INDEX_BY_TOOL_NAME.get(tool_name)
    if not index_name:
        raise ValueError(f"Unknown search tool: {tool_name}")
    return search_index(query=query, index_name=index_name, top_k=top_k)
