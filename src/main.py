"""
Aplicacao FastAPI principal
"""

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Garante que src/ esta no sys.path para imports flat
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from core.settings import get_settings
from routes import agent_workflow
from services.agents.agent import load_agents
from services.workflows.group_chat_workflow import build_workflow

# Configura logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Observabilidade
# ---------------------------------------------------------------------------

def _configure_observability() -> None:
    """Configura observabilidade do MAF quando habilitada por variaveis de ambiente."""
    settings = get_settings()
    enabled_values = {"true", "1", "yes", "on", "enabled"}
    enabled = (
        str(settings.enable_otel or "").strip().lower() in enabled_values
        or str(settings.enable_instrumentation or "").strip().lower() in enabled_values
    )
    if not enabled:
        return

    try:
        from agent_framework.observability import configure_otel_providers
        configure_otel_providers()
        logger.info("OpenTelemetry do Agent Framework habilitado")
    except ImportError:
        logger.warning("agent_framework.observability nao disponivel — OTel ignorado")


_configure_observability()


# ---------------------------------------------------------------------------
# Startup / Shutdown
# ---------------------------------------------------------------------------

def _build_runner(config_path: str):
    """Carrega agentes e monta o runner (single ou groupchat)."""
    logger.info("Carregando agentes de '%s' ...", config_path)
    t0 = time.perf_counter()
    agents, workflow_config = load_agents(config_path=config_path)
    logger.info(
        "load_agents concluido em %.2fs — %d agente(s)",
        time.perf_counter() - t0,
        len(agents),
    )

    workflow_type = workflow_config.get("type", "groupchat").lower()
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    if workflow_type == "single":
        runner = agents[start_name]
        logger.info("Modo: single — agente '%s'", start_name)
    elif workflow_type == "groupchat":
        t1 = time.perf_counter()
        runner = build_workflow(config_path=config_path)
        logger.info("Modo: groupchat — workflow montado em %.2fs", time.perf_counter() - t1)
    else:
        raise ValueError(f"workflow.type '{workflow_type}' nao suportado")

    return runner, workflow_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = os.getenv("AGENT_CONFIG", "group_chat_workflow.yaml")
    logger.info("=== STARTUP === AGENT_CONFIG=%s", config_path)
    t_start = time.perf_counter()

    runner, workflow_config = _build_runner(config_path=config_path)
    app.state.runner = runner
    app.state.workflow_config = workflow_config
    app.state.config_path = config_path

    logger.info(
        "=== READY === Startup total: %.2fs — tipo=%s",
        time.perf_counter() - t_start,
        workflow_config.get("type"),
    )
    yield
    logger.info("=== SHUTDOWN ===")


# ---------------------------------------------------------------------------
# App FastAPI
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Hub de Demandas - Agent",
    description="""
    API de orquestracao de agentes especializados.

    ## Funcionalidades

    * **Orquestracao multi-agente**: GroupChat com roteamento automatico
    * **Agente unico**: Execucao direta sem orquestrador
    * **RAG**: Integracao com Azure AI Search por dominio
    * **Conversas multi-turn**: Suporte a threads

    ## Autenticacao

    - **API Key**: Header `X-API-Key`
    - **Bearer Token**: Header `Authorization: Bearer <token>` (JWT Entra ID)
    - `AUTH_ENABLED`: true/false (padrao: false em dev)
    """,
    version="1.0.0",
    lifespan=lifespan,
    tags_metadata=[
        {
            "name": "workflow",
            "description": (
                "Endpoints para execucao de workflows de orquestracao de "
                "agentes. Permite enviar mensagens e receber respostas dos "
                "agentes especializados."
            ),
        },
    ],
)

# Configura CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# ---------------------------------------------------------------------------
# Rotas base
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    """Endpoint raiz da API"""
    return {
        "name": "Hub de Demandas - Agent",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint para monitoramento"""
    workflow_config = getattr(app.state, "workflow_config", {})
    return {
        "status": "ok",
        "config": getattr(app.state, "config_path", None),
        "workflow_type": workflow_config.get("type"),
    }


# Registra as rotas
app.include_router(agent_workflow.router)
