"""
Aplicação FastAPI principal
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.routes import groupchat_workflow

# Configura logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Cria a aplicação FastAPI
app = FastAPI(
    title="Hub de Demandas - Agent",
    description="""
    API de orquestração de agentes especializados para a Ultragaz.

    ## Funcionalidades

    * **Workflow de Orquestração**: Sistema de Agent_Orquestrador que roteia perguntas para agentes especializados
    * **Agentes Especializados**: SSMA, ESG, Jurídico, SNOW e GMO
    * **RAG (Retrieval-Augmented Generation)**: Agentes SSMA, ESG, Jurídico e GMO consultam base de conhecimento corporativa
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

    * **Agent_Orquestrador**: Orquestrador que direciona perguntas
    * **SSMA**: Segurança, Saúde e Meio Ambiente (com RAG)
    * **ESG**: Environmental, Social and Governance (com RAG)
    * **Jurídico**: Questões legais e contratuais (com RAG)
    * **SNOW**: ServiceNow e processos de TI
    * **GMO**: Gestão de Mudanças Organizacionais (com RAG)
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
app.include_router(groupchat_workflow.router)
