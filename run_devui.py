"""
Script para iniciar o DevUI com registro programático dos agentes
Compatível com a nova estrutura do projeto
"""

from agent_framework.devui import serve

from src.services.agent_service import (
    create_responses_client,
    create_esg_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.services.workflow_service import workflow_service

# Cria o cliente Azure OpenAI Responses
_responses_client = create_responses_client()

# Cria todos os agentes
Supervisor = create_supervisor_agent(_responses_client)
Agente_SSMA = create_ssma_agent(_responses_client)
Agente_ESG = create_esg_agent(_responses_client)
Agente_Juridico = create_juridico_agent(_responses_client)
Agente_SNOW = create_snow_agent(_responses_client)
Agente_GMO = create_gmo_agent(_responses_client)


ultragaz_workflow = workflow_service._get_or_create_workflow()

entities = [
    ultragaz_workflow,
    Supervisor,
    Agente_SSMA,
    Agente_ESG,
    Agente_Juridico,
    Agente_SNOW,
    Agente_GMO,
]


serve(
    entities=entities,
    port=8081,
    host="127.0.0.1",
    auto_open=True,
)
