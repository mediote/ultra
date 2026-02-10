"""
Serviço de orquestração de workflows GroupChat
"""

import uuid
from typing import List, Optional, cast

from agent_framework import ChatMessage, GroupChatBuilder, Role, WorkflowOutputEvent

# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIResponsesClient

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


class GroupChatService:
    """Serviço para gerenciar workflows de GroupChat"""

    def __init__(self):
        self._responses_client: Optional[AzureOpenAIResponsesClient] = None
        self._supervisor = None
        self._agents = {}
        self._workflow = None

    def _get_responses_client(self) -> AzureOpenAIResponsesClient:
        """Obtém ou cria o cliente Azure OpenAI Responses"""
        if self._responses_client is None:
            self._responses_client = create_responses_client()
        return self._responses_client

    def _get_agents(self):
        """Obtém ou cria os agentes"""
        if self._supervisor is None:
            responses_client = self._get_responses_client()
            self._supervisor = create_supervisor_agent(responses_client)
            self._agents = {
                "Agent_Ultra": create_geral_agent(responses_client),
                "Agente_SSMA": create_ssma_agent(responses_client),
                "Agente_ESG": create_esg_agent(responses_client),
                "Agente_Juridico": create_juridico_agent(responses_client),
                "Agente_SNOW": create_snow_agent(responses_client),
                "Agente_GMO": create_gmo_agent(responses_client),
            }
        return self._supervisor, self._agents

    def _get_or_create_workflow(self):
        """Obtém ou cria uma instância do workflow"""
        if self._workflow is None:
            supervisor, agents = self._get_agents()
            self._workflow = (
                GroupChatBuilder()
                .with_orchestrator(agent=supervisor)
                .participants(list(agents.values()))
                .build()
            )
        return self._workflow

    async def run_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> tuple[List[ChatMessage], str]:
        """Executa o workflow e retorna a conversa final"""
        workflow = self._get_or_create_workflow()
        thread_id_used = thread_id or str(uuid.uuid4())
        messages = [ChatMessage(role=Role.USER, text=user_query)]

        async for event in workflow.run_stream(messages):
            if isinstance(event, WorkflowOutputEvent):
                return cast(List[ChatMessage], event.data), thread_id_used

        return [], thread_id_used


# Instância singleton do serviço
groupchat_service = GroupChatService()
