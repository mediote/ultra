"""
Tool para busca em índice vetorial usando Azure AI Search
"""

from typing import List, Optional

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


def search_vector_index(
    query: str,
    top: int = 5,
    filter: Optional[str] = None,
    vector_field: str = "contentVector",
) -> str:
    """
    Busca documentos em um índice vetorial do Azure AI Search usando busca semântica vetorial.

    Args:
        query: Texto da consulta para busca
        top: Número máximo de resultados a retornar (padrão: 5)
        filter: Filtro OData opcional para refinar a busca (ex: "category eq 'SSMA'")
        vector_field: Nome do campo vetorial no índice (padrão: "contentVector")

    Returns:
        String formatada com os resultados da busca, incluindo conteúdo relevante e metadados
    """
    if not AZURE_SEARCH_ENDPOINT or not AZURE_SEARCH_INDEX_NAME:
        return "Erro: Azure Search não configurado. Configure AZURE_SEARCH_ENDPOINT e AZURE_SEARCH_INDEX_NAME no .env"

    try:
        # Gera embedding da query
        query_vector = _get_embedding(query)

        if not query_vector:
            return "Erro: Não foi possível gerar embedding da consulta."

        # Cria cliente do Azure Search
        if AZURE_SEARCH_API_KEY:
            credential = AzureKeyCredential(AZURE_SEARCH_API_KEY)
        else:
            # Tenta usar AzureCliCredential se não houver API key
            credential = AzureCliCredential()

        search_client = SearchClient(
            endpoint=AZURE_SEARCH_ENDPOINT.rstrip("/"),
            index_name=AZURE_SEARCH_INDEX_NAME,
            credential=credential,
        )

        # Cria query vetorial
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=top,
            fields=vector_field,
        )

        # Executa busca
        search_options = {
            "vector_queries": [vector_query],
            "top": top,
            "select": ["*"],  # Retorna todos os campos
        }

        if filter:
            search_options["filter"] = filter

        results = search_client.search(
            search_text="",  # Para busca puramente vetorial, deixe vazio
            **search_options,
        )

        # Formata resultados
        formatted_results = []
        for idx, result in enumerate(results, 1):
            # Extrai campos comuns (ajuste conforme seu schema)
            content = result.get(
                "content", result.get("text", result.get("description", ""))
            )
            title = result.get(
                "title", result.get("name", result.get("filename", "Sem título"))
            )
            url = result.get("url", result.get("source", result.get("filepath", "")))
            score = result.get("@search.score", 0)

            # Limita o conteúdo para não ficar muito longo
            if content and len(content) > 500:
                content = content[:500] + "..."

            formatted_result = f"""
**{idx}. {title}** (Relevância: {score:.2f})
{content}
"""
            if url:
                formatted_result += f"📎 Fonte: {url}\n"

            formatted_results.append(formatted_result)

        if not formatted_results:
            return f"Nenhum resultado encontrado para a consulta: '{query}'. Tente reformular a pergunta ou verificar se o índice contém documentos relacionados."

        return f"""**Resultados da busca** (encontrados {len(formatted_results)} resultado(s)):

{''.join(formatted_results)}

*Use essas informações para responder à pergunta do usuário de forma precisa e contextualizada.*
"""

    except Exception as e:
        return f"Erro ao buscar no índice vetorial: {str(e)}"
