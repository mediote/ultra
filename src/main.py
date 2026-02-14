"""
Aplicação FastAPI principal
"""

import logging

from agent_framework.observability import configure_otel_providers
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.core.settings import get_settings
from src.routes import agent_workflow

# Configura logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _configure_observability() -> None:
    """Configura observabilidade do MAF quando habilitada por variáveis de ambiente."""
    settings = get_settings()
    enabled_values = {"true", "1", "yes", "on", "enabled"}
    enabled = str(settings.enable_otel or "").strip().lower() in enabled_values or str(
        settings.enable_instrumentation or ""
    ).strip().lower() in enabled_values
    if not enabled:
        return

    configure_otel_providers()
    logger.info("OpenTelemetry do Agent Framework habilitado")


_configure_observability()

# Cria a aplicação FastAPI
app = FastAPI(
    title="Hub de Demandas - Agent",
    description="""
    API de orquestração de agentes especializados para a Ultragaz.

    ## Funcionalidades

    * **Agente Único com Skills Dinâmicas**: Classificação por domínio e carregamento de skills em tempo de execução
    * **Domínios Especializados**: SSMA, ESG, Jurídico, SNOW, GMO e Volume/Margem
    * **RAG (Retrieval-Augmented Generation)**: Integração com Azure AI Search por domínio
    * **Conversas Multi-turn**: Suporte a conversas contínuas através de threads

    ## Autenticação

    A API requer autenticação via:
    - **API Key**: Header `X-API-Key` (para serviços)
    - **Bearer Token**: Header `Authorization: Bearer <token>` (JWT do Entra ID)

    Configure as variáveis de ambiente:
    - `API_KEY`: Chave de API para autenticação de serviços
    - `ENTRA_TENANT_ID`: Tenant ID do Entra ID
    - `ENTRA_CLIENT_ID`: Client ID da aplicação Entra ID
    - `ENTRA_AUDIENCE`: Audience esperado no token JWT
    - `AUTH_ENABLED`: true/false para habilitar/desabilitar autenticação (padrão: true)

    ## Agentes Disponíveis

    * **Ultra**: Agente principal com roteamento por skill
    * **SSMA**: Segurança, Saúde e Meio Ambiente (RAG)
    * **ESG**: Environmental, Social and Governance (RAG)
    * **Jurídico**: Questões legais e contratuais (RAG)
    * **SNOW**: ServiceNow e processos de TI
    * **GMO**: Gestão de Mudanças Organizacionais (RAG)
    * **Volume/Margem**: Inteligência comercial (Databricks + Plotly)
    """,
    version="1.0.0",
    contact={
        "name": "Ultragaz",
        "email": "suporte@ultragaz.com.br",
    },
    license_info={
        "name": "Proprietary",
    },
    tags_metadata=[
        {
            "name": "workflow",
            "description": (
                "Endpoint para execução de workflows de orquestração de "
                "agentes. Permite enviar mensagens e receber respostas dos "
                "agentes especializados."
            ),
        },
    ],
)

# Configura CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, especificar origens permitidas
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# Rota raiz
@app.get("/")
async def root():
    """Endpoint raiz da API"""
    return {
        "name": "Hub de Demandas - Agent",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


# Rota de health check (necessária para Docker healthcheck)
@app.get("/health")
async def health_check():
    """Health check endpoint para monitoramento"""
    return {"status": "ok"}


# Registra as rotas
app.include_router(agent_workflow.router)
