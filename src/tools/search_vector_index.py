"""
Tool for vector search in Azure AI Search index.
Follows Microsoft Agent Framework RAG patterns for knowledge base search.
Based on the pattern from Microsoft Agent Framework documentation.
"""

from typing import Any, Dict, List, Optional

from agent_framework import tool
from azure.core.credentials import AzureKeyCredential
from azure.identity import AzureCliCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import AzureOpenAI

from src.config import (
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_API_VERSION,
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME,
    AZURE_OPENAI_ENDPOINT,
    AZURE_SEARCH_API_KEY,
    AZURE_SEARCH_ENDPOINT,
    AZURE_SEARCH_INDEX_NAME,
)


def _get_search_client() -> SearchClient:
    """Cria e retorna o cliente do Azure Search"""
    if AZURE_SEARCH_API_KEY:
        credential = AzureKeyCredential(AZURE_SEARCH_API_KEY)
    else:
        credential = AzureCliCredential()

    return SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT.rstrip("/"),
        index_name=AZURE_SEARCH_INDEX_NAME,
        credential=credential,
    )


def _get_embedding(text: str) -> List[float]:
    """
    Gera embedding do texto usando Azure OpenAI

    Args:
        text: Texto para gerar embedding

    Returns:
        Lista de floats representando o vetor de embedding
    """
    try:
        if not AZURE_OPENAI_ENDPOINT:
            raise ValueError("AZURE_OPENAI_ENDPOINT não configurado")

        # Usa API key se disponível, caso contrário usa AzureCliCredential
        if AZURE_OPENAI_API_KEY:
            client = AzureOpenAI(
                azure_endpoint=AZURE_OPENAI_ENDPOINT.rstrip("/"),
                api_version=AZURE_OPENAI_API_VERSION,
                api_key=AZURE_OPENAI_API_KEY,
            )
        else:
            credential = AzureCliCredential()
            client = AzureOpenAI(
                azure_endpoint=AZURE_OPENAI_ENDPOINT.rstrip("/"),
                api_version=AZURE_OPENAI_API_VERSION,
                credential=credential,
            )

        # Usa o deployment de embedding configurado
        embedding_model = AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME

        response = client.embeddings.create(
            model=embedding_model,
            input=text,
        )

        return response.data[0].embedding
    except Exception as e:
        # Fallback: retorna lista vazia se houver erro
        print(f"Erro ao gerar embedding: {e}")
        return []


@tool(
    name="search_vector_index",
    description="Search the knowledge base for relevant documents using Azure AI Search (hybrid search: lexical + vector). Use this tool to find relevant information from the knowledge base before answering questions. Always cite the source document when available.",
)
def search_vector_index(
    query: str,
    top_k: int = 5,
    filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Busca documentos no índice vetorial do Azure AI Search usando busca híbrida (lexical + vetorial).

    Args:
        query: Texto da consulta para busca
        top_k: Número máximo de resultados a retornar (padrão: 5)
        filter: Filtro OData opcional para refinar a busca (ex: "category eq 'SSMA'")

    Returns:
        Lista de dicionários com os resultados da busca, incluindo conteúdo relevante e metadados
    """
    if not AZURE_SEARCH_ENDPOINT or not AZURE_SEARCH_INDEX_NAME:
        return []

    try:
        client = _get_search_client()

        # Gera embedding para busca vetorial
        query_vector = _get_embedding(query)

        # Prepara opções de busca
        search_options = {
            "search_text": query,  # Busca lexical
            "top": top_k,
            "select": [
                "title",
                "chunk",
                "chunk_id",
                "parent_id",
            ],
        }

        # Adiciona busca vetorial se embedding foi gerado com sucesso
        if query_vector:
            vector_query = VectorizedQuery(
                vector=query_vector,
                k_nearest_neighbors=top_k,
                fields="text_vector",  # Campo vetorial no índice
            )
            search_options["vector_queries"] = [vector_query]

        # Adiciona filtro se fornecido
        if filter:
            search_options["filter"] = filter

        # Executa busca
        response = client.search(**search_options)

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

        # Ordena por score (maior primeiro)
        results.sort(key=lambda x: x["score"], reverse=True)

        return results

    except Exception as e:
        print(f"Erro ao buscar no índice vetorial: {e}")
        return []
