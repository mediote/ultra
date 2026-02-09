"""
Rotas do agente
"""

from fastapi import APIRouter, HTTPException, Path

from src.schemas.schemas import AgentInfo
from src.services.workflow_service import workflow_service

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get(
    "",
    response_model=list[AgentInfo],
    summary="Listar agentes",
    description="""
    Retorna uma lista de todos os agentes disponíveis no sistema.
    
    Cada agente possui:
    - Nome único (identificador)
    - Descrição de suas capacidades e função
    
    **Agentes disponíveis**:
    - Supervisor: Orquestrador que roteia perguntas
    - Agente_SSMA: Segurança, Saúde e Meio Ambiente (com RAG)
    - Agente_ESG: Environmental, Social and Governance (com RAG)
    - Agente_Juridico: Questões legais e contratuais
    - Agente_SNOW: ServiceNow e processos de TI
    - Agente_GMO: Gestão de Mudanças Organizacionais (com RAG)
    """,
    response_description="Lista de agentes disponíveis com suas informações",
    responses={
        200: {
            "description": "Lista de agentes retornada com sucesso",
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {
                "application/json": {
                    "example": {"detail": "Erro ao listar agentes"}
                }
            },
        },
    },
)
async def list_agents():
    """
    Lista todos os agentes disponíveis no sistema.
    
    Returns:
        Lista de AgentInfo com nome e descrição de cada agente
    """
    try:
        agents_info = workflow_service.get_agents_info()
        return [
            AgentInfo(
                name=info["name"],
                description=info.get("description") or f"Agente {info['name']}",
            )
            for info in agents_info.values()
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{agent_name}",
    response_model=AgentInfo,
    summary="Obter informações de um agente",
    description="""
    Retorna informações detalhadas sobre um agente específico.
    
    **Nomes de agentes válidos**:
    - `Supervisor`
    - `Agente_SSMA`
    - `Agente_ESG`
    - `Agente_Juridico`
    - `Agente_SNOW`
    - `Agente_GMO`
    
    Use o endpoint `/agent` (sem parâmetro) para listar todos os agentes disponíveis.
    """,
    response_description="Informações do agente solicitado",
    responses={
        200: {
            "description": "Informações do agente retornadas com sucesso",
        },
        404: {
            "description": "Agente não encontrado",
            "content": {
                "application/json": {
                    "example": {"detail": "Agente 'NomeInvalido' não encontrado"}
                }
            },
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {
                "application/json": {
                    "example": {"detail": "Erro ao obter informações do agente"}
                }
            },
        },
    },
)
async def get_agent(
    agent_name: str = Path(
        ...,
        description="Nome do agente a ser consultado",
        example="Agente_SSMA",
    )
):
    """
    Retorna informações sobre um agente específico.
    
    Args:
        agent_name: Nome do agente (ex: 'Agente_SSMA', 'Supervisor')
        
    Returns:
        AgentInfo com nome e descrição do agente
        
    Raises:
        HTTPException 404: Se o agente não for encontrado
    """
    try:
        agents_info = workflow_service.get_agents_info()
        if agent_name not in agents_info:
            raise HTTPException(
                status_code=404, detail=f"Agente '{agent_name}' não encontrado"
            )

        info = agents_info[agent_name]
        return AgentInfo(
            name=info["name"],
            description=info.get("description") or f"Agente {info['name']}",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
