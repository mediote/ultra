"""
Tool for searching documents in Azure AI Search index.
Generic implementation that accepts index name as parameter.
"""

from typing import Any, Dict, List

from agent_framework import tool
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from src.core.settings import get_settings

# Obtém as configurações
settings = get_settings()


def _get_search_client(index_name: str) -> SearchClient:
    """Cria e retorna o cliente do Azure Search para um índice específico"""
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=index_name,
        credential=AzureKeyCredential(settings.azure_search_api_key),
    )


def _search_index(query: str, index_name: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Função helper interna que realiza a busca.
    Não é uma tool, apenas lógica compartilhada.
    """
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
                "parent_id": doc.get("parent_id"),
                "chunk_id": doc.get("chunk_id"),
                "score": doc.get("@search.score", 0),
                "is_authoritative": True,
            }
        )

    results.sort(key=lambda x: x["score"], reverse=True)
    return results


def create_search_tool(index_name: str, tool_name: str = None, description: str = None):
    """
    Cria uma tool de busca configurada para um índice específico.
    
    Args:
        index_name: Nome do índice do Azure Search
        tool_name: Nome da tool (opcional, padrão: "search_vector_index")
        description: Descrição da tool (opcional)
    
    Returns:
        Uma função tool decorada com @tool que já tem o índice configurado
    """
    if tool_name is None:
        tool_name = f"search_{index_name.lower().replace('-', '_')}"
    
    if description is None:
        description = f"Search documents in {index_name} index using Azure AI Search (lexical search)."
    
    @tool(
        name=tool_name,
        description=description,
    )
    def search_tool(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Busca documentos no índice configurado.
        
        Args:
            query: Texto da consulta para busca
            top_k: Número máximo de resultados a retornar (padrão: 5)
        
        Returns:
            Lista de dicionários com os resultados da busca
        """
        return _search_index(query=query, index_name=index_name, top_k=top_k)
    
    return search_tool


@tool(
    name="search_vector_index",
    description="Search documents in Azure AI Search index using lexical search. Use this tool to find relevant information from the knowledge base.",
)
def search_vector_index(
    query: str,
    index_name: str,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Busca documentos em um índice do Azure AI Search usando busca lexical.
    
    Args:
        query: Texto da consulta para busca
        index_name: Nome do índice do Azure Search a ser consultado
        top_k: Número máximo de resultados a retornar (padrão: 5)
    
    Returns:
        Lista de dicionários com os resultados da busca
    """
    return _search_index(query=query, index_name=index_name, top_k=top_k)
