"""
Módulo de agentes especializados.
"""

from src.maf.agents.agent_service import (
    create_chat_client,
    create_esg_agent,
    create_geral_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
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
]
