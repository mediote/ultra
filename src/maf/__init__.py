"""
Módulo MAF (Microsoft Agent Framework).

Contém módulos relacionados ao agent framework:
- agents: Agentes especializados
- workflows: Workflows de orquestração
- tools: Ferramentas de busca e RAG
"""

from src.maf.agents import (
    create_chat_client,
    create_esg_agent,
    create_geral_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.maf.workflows.group_chat.groupchat_service import (
    groupchat_workflow,
    groupchat_workflow_stream,
)

__all__ = [
    "create_chat_client",
    "create_supervisor_agent",
    "create_ssma_agent",
    "create_esg_agent",
    "create_juridico_agent",
    "create_snow_agent",
    "create_gmo_agent",
    "create_geral_agent",
    "groupchat_workflow",
    "groupchat_workflow_stream",
]
