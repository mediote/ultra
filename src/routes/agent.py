"""
Rotas do agente
"""

from fastapi import APIRouter, HTTPException

from src.schemas.schemas import AgentInfo
from src.services.workflow_service import workflow_service

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("", response_model=list[AgentInfo])
async def list_agents():
    """Lista todos os agentes disponíveis"""
    try:
        agents_info = workflow_service.get_agents_info()
        return [
            AgentInfo(name=info["name"], description=info["description"])
            for info in agents_info.values()
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{agent_name}", response_model=AgentInfo)
async def get_agent(agent_name: str):
    """Retorna informações sobre um agente específico"""
    try:
        agents_info = workflow_service.get_agents_info()
        if agent_name not in agents_info:
            raise HTTPException(
                status_code=404, detail=f"Agente '{agent_name}' não encontrado"
            )

        info = agents_info[agent_name]
        return AgentInfo(name=info["name"], description=info["description"])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
