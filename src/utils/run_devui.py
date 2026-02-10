"""
Script para iniciar o DevUI com registro programático dos agentes
Compatível com a nova estrutura do projeto
"""

import sys
from pathlib import Path

# Adiciona o diretório raiz do projeto ao sys.path
# para permitir imports relativos independente de onde o script é executado
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from agent_framework.devui import serve

from src.services.agent_service import (
    create_esg_agent,
    create_geral_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_responses_client,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.services.groupchat_service import groupchat_service

# Cria o cliente Azure OpenAI Responses
_responses_client = create_responses_client()

# Cria todos os agentes
Agent_Orquestrador = create_supervisor_agent(_responses_client)
Agent_Ultra = create_geral_agent(_responses_client)
Agente_SSMA = create_ssma_agent(_responses_client)
Agente_ESG = create_esg_agent(_responses_client)
Agente_Juridico = create_juridico_agent(_responses_client)
Agente_SNOW = create_snow_agent(_responses_client)
Agente_GMO = create_gmo_agent(_responses_client)


ultragaz_workflow = groupchat_service._get_or_create_workflow()

entities = [
    ultragaz_workflow,
    Agent_Orquestrador,
    Agent_Ultra,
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
