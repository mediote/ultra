"""FastAPI entrypoint for the agent runtime."""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from routes.agent_workflow import router as workflow_router
from services.agents.agent import load_agents
from services.workflows.group_chat_workflow import build_workflow


def _build_runner(config_path: str):
    agents, workflow_config = load_agents(config_path=config_path)
    workflow_type = workflow_config.get("type", "groupchat").lower()
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    if workflow_type == "single":
        runner = agents[start_name]
    elif workflow_type == "groupchat":
        runner = build_workflow(config_path=config_path)
    else:
        raise ValueError(f"workflow.type '{workflow_type}' nao suportado")

    return runner, workflow_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = os.getenv("AGENT_CONFIG", "group_chat_workflow.yaml")
    runner, workflow_config = _build_runner(config_path=config_path)
    app.state.runner = runner
    app.state.workflow_config = workflow_config
    app.state.config_path = config_path
    yield


app = FastAPI(
    title="MAF PG Test API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workflow_router)


@app.get("/health")
async def health():
    workflow_config = getattr(app.state, "workflow_config", {})
    return {
        "status": "ok",
        "config": getattr(app.state, "config_path", None),
        "workflow_type": workflow_config.get("type"),
    }
