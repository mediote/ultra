"""
Tool para carregar documentos do SharePoint para contexto
"""

from typing import List, Optional

import requests
from azure.identity import AzureCliCredential, DefaultAzureCredential

from src.config import (
    AZURE_OPENAI_API_KEY,
    SHAREPOINT_LISTA_DOCUMENTOS_SSMA,
    SHAREPOINT_SITE_URL,
)


def carregar_documentos_sharepoint(
    site_url: Optional[str] = None,
    lista_nome: Optional[str] = None,
    top: int = 5,
    filtro: Optional[str] = None,
) -> str:
    """
    Carrega documentos do SharePoint para fornecer contexto ao agente SSMA.

    Args:
        site_url: URL do site do SharePoint (ex: https://seu-tenant.sharepoint.com/sites/SSMA)
                  Se não fornecido, usa SHAREPOINT_SITE_URL do config
        lista_nome: Nome da lista/biblioteca de documentos (padrão: "Documentos SSMA")
                    Se não fornecido, usa SHAREPOINT_LISTA_DOCUMENTOS_SSMA do config
        top: Número máximo de documentos a carregar (padrão: 5)
        filtro: Filtro OData opcional (ex: "Title eq 'Manual SSMA'")

    Returns:
        String formatada com o conteúdo dos documentos carregados
    """
    try:
        # Usa valores padrão do config se não fornecidos
        site_url = site_url or SHAREPOINT_SITE_URL
        lista_nome = lista_nome or SHAREPOINT_LISTA_DOCUMENTOS_SSMA

        if not site_url:
            return "Erro: URL do SharePoint não configurada. Configure SHAREPOINT_SITE_URL no .env"
        # Usa Azure Identity para autenticação
        if AZURE_OPENAI_API_KEY:
            # Se tiver API key, pode usar DefaultAzureCredential
            credential = DefaultAzureCredential()
        else:
            credential = AzureCliCredential()

        # Obter token de acesso
        token = credential.get_token("https://graph.microsoft.com/.default").token

        # Extrair informações do site URL
        # Formato esperado: https://tenant.sharepoint.com/sites/site-name
        if "/sites/" in site_url:
            parts = site_url.split("/sites/")
            tenant = parts[0].replace("https://", "").split(".sharepoint.com")[0]
            site_path = parts[1].split("/")[0]
        else:
            return "Erro: URL do SharePoint inválida. Use o formato: https://tenant.sharepoint.com/sites/site-name"

        # Construir URL da API do Microsoft Graph
        graph_url = f"https://graph.microsoft.com/v1.0/sites/{tenant}.sharepoint.com:/sites/{site_path}"

        # Obter informações do site
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

        site_response = requests.get(graph_url, headers=headers)
        if site_response.status_code != 200:
            return f"Erro ao acessar o site do SharePoint: {site_response.status_code}"

        site_id = site_response.json().get("id")

        # Buscar a lista/biblioteca de documentos
        lists_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists"
        lists_response = requests.get(lists_url, headers=headers)

        if lists_response.status_code != 200:
            return f"Erro ao buscar listas do SharePoint: {lists_response.status_code}"

        lists_data = lists_response.json().get("value", [])
        lista_id = None

        for lista in lists_data:
            if (
                lista.get("displayName") == lista_nome
                or lista.get("name") == lista_nome
            ):
                lista_id = lista.get("id")
                break

        if not lista_id:
            return f"Erro: Lista '{lista_nome}' não encontrada no SharePoint. Listas disponíveis: {', '.join([l.get('displayName') for l in lists_data[:5]])}"

        # Buscar itens da lista
        items_url = (
            f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{lista_id}/items"
        )
        params = {"$top": top, "$expand": "fields", "$select": "id,fields"}

        if filtro:
            params["$filter"] = filtro

        items_response = requests.get(items_url, headers=headers, params=params)

        if items_response.status_code != 200:
            return f"Erro ao buscar documentos: {items_response.status_code}"

        items_data = items_response.json().get("value", [])

        if not items_data:
            return f"Nenhum documento encontrado na lista '{lista_nome}'."

        # Formatar documentos para contexto
        documentos_formatados = []
        for idx, item in enumerate(items_data, 1):
            fields = item.get("fields", {})
            titulo = fields.get("Title", fields.get("FileLeafRef", f"Documento {idx}"))
            descricao = fields.get("Description", "")
            url = fields.get("webUrl", "")

            # Tentar obter conteúdo do arquivo se for um documento
            conteudo = ""
            if "File" in fields and fields.get("File"):
                file_ref = fields.get("File", {}).get("ServerRelativeUrl", "")
                if file_ref:
                    # Buscar conteúdo do arquivo
                    file_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:{file_ref}"
                    file_response = requests.get(file_url, headers=headers)
                    if file_response.status_code == 200:
                        file_data = file_response.json()
                        # Se for um arquivo de texto, tentar baixar conteúdo
                        if file_data.get("@microsoft.graph.downloadUrl"):
                            download_url = file_data.get("@microsoft.graph.downloadUrl")
                            content_response = requests.get(download_url)
                            if content_response.status_code == 200:
                                # Tentar ler como texto (limitado a primeiros 1000 caracteres)
                                try:
                                    conteudo = content_response.text[:1000]
                                except:
                                    conteudo = "[Conteúdo binário não legível]"

            doc_info = f"""
**{idx}. {titulo}**
"""
            if descricao:
                doc_info += f"Descrição: {descricao}\n"
            if conteudo:
                doc_info += f"Conteúdo: {conteudo}\n"
            if url:
                doc_info += f"URL: {url}\n"

            documentos_formatados.append(doc_info)

        resultado = f"""**Documentos carregados do SharePoint** ({len(documentos_formatados)} documento(s)):

{''.join(documentos_formatados)}

*Use essas informações para responder à pergunta do usuário de forma precisa e contextualizada.*
"""

        return resultado

    except Exception as e:
        return f"Erro ao carregar documentos do SharePoint: {str(e)}. Verifique as configurações de autenticação e URL do site."
