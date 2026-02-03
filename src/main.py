"""
Aplicação FastAPI principal
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.routes import agent, health, workflow

# Cria a aplicação FastAPI
app = FastAPI(
    title="Ultragaz Orchestration Agent",
    description="API de orquestração de agentes Ultragaz com Supervisor e agentes especializados",
    version="1.0.0",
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


@app.get("/")
async def root():
    """Endpoint raiz"""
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
