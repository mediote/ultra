"""
Tool for searching documents in Azure AI Search index.
Generic implementation that accepts index name as parameter.
"""

import logging
from contextvars import ContextVar
from typing import Any, Dict, List

from agent_framework import tool
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from src.core.settings import get_settings

logger = logging.getLogger(__name__)

# Obtém as configurações
settings = get_settings()

# ContextVar para armazenar resultados de busca por requisição (async-safe)
# Cada request async tem seu próprio contexto
_collected_search_results: ContextVar[List[Dict[str, Any]]] = ContextVar(
    "_collected_search_results", default=[]
)


def clear_search_results():
    """Limpa os resultados coletados. Chamar antes de cada workflow run."""
    _collected_search_results.set([])


def get_collected_search_results() -> List[Dict[str, Any]]:
    """Retorna todos os resultados de busca coletados durante o workflow."""
    return _collected_search_results.get([])


def _get_search_client(index_name: str) -> SearchClient:
    """Cria e retorna o cliente do Azure Search para um índice específico"""
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=index_name,
        credential=AzureKeyCredential(settings.azure_search_api_key),
    )


def _search_index(
    query: str, index_name: str, top_k: int = None
) -> List[Dict[str, Any]]:
    """
    Função helper interna que realiza a busca.
    Não é uma tool, apenas lógica compartilhada.
    """
    if top_k is None:
        top_k = settings.azure_search_top_k

    client = _get_search_client(index_name)

    response = client.search(
        search_text=query,
        top=top_k,
        select=[
            "title",
            "chunk",
            "chunk_id",
            "parent_id",
        ],
    )

    results: List[Dict[str, Any]] = []

    for doc in response:
        chunk = (doc.get("chunk") or "").strip()
        if not chunk:
            continue

        results.append(
            {
                "content": chunk,
                "title": doc.get("title"),
            }
        )

    return results


def create_search_tool(index_name: str, tool_name: str = None, description: str = None):
    """
    Cria uma tool de busca configurada para um índice específico.

    Args:
        index_name: Nome do índice do Azure Search
        tool_name: Nome da tool (opcional, padrão gerado automaticamente)
        description: Descrição da tool (opcional)

    Returns:
        Uma função tool decorada com @tool que já tem o índice configurado
    """
    if tool_name is None:
        tool_name = f"search_{index_name.lower().replace('-', '_')}"

    if description is None:
        description = (
            f"Search documents in {index_name} index using Azure AI Search "
            "(lexical search)."
        )

    @tool(
        name=tool_name,
        description=description,
    )
    def search_tool(query: str, top_k: int = None) -> List[Dict[str, Any]]:
        """
        Busca documentos no índice configurado.

        Args:
            query: Texto da consulta para busca
            top_k: Número máximo de resultados a retornar
                   (padrão: valor de AZURE_SEARCH_TOP_K)

        Returns:
            Lista de dicionários com os resultados da busca
        """
        results = _search_index(query=query, index_name=index_name, top_k=top_k)

        # Armazena resultados para extração de citações posterior
        collected = _collected_search_results.get([])
        collected.extend(results)
        _collected_search_results.set(collected)
        logger.info(
            f"[SEARCH] {index_name}: {len(results)} resultados para '{query[:50]}'"
        )

        return results

    return search_tool
