"""
Script para iniciar o DevUI com registro programático dos agentes
Compatível com a nova estrutura do projeto
"""

from agent_framework.devui import serve

from src.services.agent_service import (
    create_chat_client,
    create_clima_agent,
    create_esg_agent,
    create_hub_demanda_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.services.workflow_service import workflow_service

# Cria o cliente de chat
_chat_client = create_chat_client()

# Cria todos os agentes
Supervisor = create_supervisor_agent(_chat_client)
Agente_SSMA = create_ssma_agent(_chat_client)
Agente_ESG = create_esg_agent(_chat_client)
Agente_Juridico = create_juridico_agent(_chat_client)
Agente_SNOW = create_snow_agent(_chat_client)
Agente_Clima = create_clima_agent(_chat_client)
Hub_Demanda_UG = create_hub_demanda_agent(_chat_client)


ultragaz_workflow = workflow_service._create_workflow()

entities = [
    ultragaz_workflow,
    Supervisor,
    Agente_SSMA,
    Agente_ESG,
    Agente_Juridico,
    Agente_SNOW,
    Agente_Clima,
    Hub_Demanda_UG,
]


serve(
    entities=entities,
    port=8080,
    host="127.0.0.1",
    auto_open=True,
)
