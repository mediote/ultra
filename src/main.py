"""
Aplicação FastAPI principal
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.routes import agent, health, workflow

# Cria a aplicação FastAPI
app = FastAPI(
    title="Hub de Demandas - Agent",
    description="""
    API de orquestração de agentes especializados para a Ultragaz.

    ## Funcionalidades

    * **Workflow de Orquestração**: Sistema de supervisor que roteia perguntas para agentes especializados
    * **Agentes Especializados**: SSMA, ESG, Jurídico, SNOW e GMO
    * **RAG (Retrieval-Augmented Generation)**: Agentes SSMA, ESG, Jurídico e GMO consultam base de conhecimento corporativa
    * **Conversas Multi-turn**: Suporte a conversas contínuas através de threads
    * **Streaming**: Respostas em tempo real via Server-Sent Events

    ## Autenticação

    Atualmente a API não requer autenticação. Em produção, configure autenticação adequada.

    ## Agentes Disponíveis

    * **Supervisor**: Orquestrador que direciona perguntas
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
                "Endpoints para execução de workflows de orquestração de "
                "agentes. Permite enviar mensagens e receber respostas dos "
                "agentes especializados."
            ),
        },
        {
            "name": "agent",
            "description": (
                "Endpoints para consultar informações sobre os agentes "
                "disponíveis no sistema."
            ),
        },
        {
            "name": "health",
            "description": "Endpoints de health check e status da aplicação.",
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
)

# Registra as rotas
app.include_router(health.router)
app.include_router(workflow.router)
app.include_router(agent.router)


@app.get(
    "/",
    summary="Informações da API",
    description=(
        "Retorna informações básicas sobre a API e endpoints disponíveis."
    ),
    tags=["root"],
    response_description=(
        "Informações da API incluindo nome, versão e endpoints disponíveis"
    ),
)
async def root():
    """
    Endpoint raiz que retorna informações sobre a API.

    Retorna:
    - Nome da aplicação
    - Versão
    - Descrição
    - Lista de endpoints disponíveis
    """
    return {
        "name": "Ultragaz Orchestration Agent",
        "version": "1.0.0",
        "description": "API de orquestração de agentes Ultragaz",
        "endpoints": {
            "health": "/health",
            "workflow": "/workflow",
            "agent": "/agent",
        },
    }
