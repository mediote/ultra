
"""
Workflow de orquestração GroupChat - Lógica de orquestração.

Este módulo contém apenas a lógica de criação e gerenciamento do workflow,
incluindo criação de agentes e construção do GroupChat.
"""

import logging
from typing import Optional

# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIChatClient
from agent_framework.orchestrations import GroupChatBuilder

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

logger = logging.getLogger(__name__)


class GroupChatWorkflow:
    """
    Classe base para orquestração de workflows GroupChat.

    Gerencia apenas a criação e configuração do workflow e agentes.
    A lógica de execução fica em classes especializadas.
    """

    def __init__(self):
        self._chat_client: Optional[AzureOpenAIChatClient] = None
        self._supervisor = None
        self._agents = {}
        self._workflow = None

    def _get_chat_client(self) -> AzureOpenAIChatClient:
        """
        Obtém ou cria o cliente Azure OpenAI Chat.

        Returns:
            Instância do AzureOpenAIChatClient.
        """
        if self._chat_client is None:
            self._chat_client = create_chat_client()
        return self._chat_client

    def _get_agents(self):
        """
        Obtém ou cria os agentes especializados e o supervisor.

        Returns:
            Tupla (supervisor, agents_dict) onde agents_dict contém todos os agentes.
        """
        if self._supervisor is None:
            chat_client = self._get_chat_client()
            self._supervisor = create_supervisor_agent(chat_client)
            self._agents = {
                "Agent_Ultra": create_geral_agent(chat_client),
                "Agente_SSMA": create_ssma_agent(chat_client),
                "Agente_ESG": create_esg_agent(chat_client),
                "Agente_Juridico": create_juridico_agent(chat_client),
                "Agente_SNOW": create_snow_agent(chat_client),
                "Agente_GMO": create_gmo_agent(chat_client),
            }
        return self._supervisor, self._agents

    def _get_or_create_workflow(self):
        """
        Obtém ou cria uma instância do workflow GroupChat.

        Returns:
            Instância do workflow GroupChat configurado.
        """
        if self._workflow is None:
            supervisor, agents = self._get_agents()
            self._workflow = GroupChatBuilder(
                participants=list(agents.values()),
                orchestrator_agent=supervisor,
            ).build()
            logger.info("Workflow GroupChat criado com sucesso")
        return self._workflow
