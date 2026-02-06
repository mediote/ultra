"""
Configurações e variáveis de ambiente
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configurações do Azure OpenAI do .env
# Remove aspas se houver
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip("\"'")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "").strip("\"'")
AZURE_OPENAI_DEPLOYMENT_NAME = os.getenv(
    "AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini"
).strip("\"'")
AZURE_OPENAI_API_VERSION = os.getenv(
    "AZURE_OPENAI_API_VERSION", "2024-02-15-preview"
).strip("\"'")

# Links e recursos
LINK_GESTAO_DEMANDAS_JURIDICAS = "Gestão de Demandas Jurídicas - Power Apps"
EMAIL_SSMA = "ssma@ultragaz.com.br"

# Caminho da pasta de prompts (dentro de src/)
PROMPTS_DIR = Path(__file__).parent / "prompts"

# Configurações da API
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

# Configurações do DevUI
DEVUI_HOST = os.getenv("DEVUI_HOST", "127.0.0.1")
DEVUI_PORT = int(os.getenv("DEVUI_PORT", "8080"))

# Configurações do Azure AI Search
AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT", "").strip("\"'")
AZURE_SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX", "").strip("\"'")
AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", AZURE_SEARCH_INDEX).strip("\"'")  # Fallback para compatibilidade
AZURE_SEARCH_API_KEY = os.getenv("AZURE_SEARCH_API_KEY", "").strip("\"'")

# Configuração do deployment de embedding (Azure OpenAI)
AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME = os.getenv(
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME", "text-embedding-ada-002"
).strip("\"'")

# Configurações do SharePoint
SHAREPOINT_SITE_URL = os.getenv("SHAREPOINT_SITE_URL", "").strip("\"'")
SHAREPOINT_LISTA_DOCUMENTOS_SSMA = os.getenv(
    "SHAREPOINT_LISTA_DOCUMENTOS_SSMA", "Documentos SSMA"
).strip("\"'")
