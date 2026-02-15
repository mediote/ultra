"""Tool unica de RAG via Azure AI Search."""

import os

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient


def rag(rag_name: str, query: str, top_k: int | None = None) -> list[dict]:
    """Busca documentos no Azure AI Search pelo indice especificado."""
    top_k = top_k or int(os.getenv("AZURE_SEARCH_TOP_K", "5"))
    client = SearchClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        index_name=rag_name,
        credential=AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"]),
    )
    results: list[dict] = []
    for doc in client.search(
        search_text=query,
        top=top_k,
        select=["title", "chunk", "chunk_id", "parent_id"],
    ):
        chunk = str(doc.get("chunk") or "").strip()
        if not chunk:
            continue

        results.append(
            {
                "title": doc.get("title"),
                "content": chunk,
                "chunk_id": doc.get("chunk_id"),
                "parent_id": doc.get("parent_id"),
            }
        )

    return results
