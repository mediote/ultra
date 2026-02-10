"""
Serviço de orquestração de workflows
"""

import uuid
from typing import Dict, List, Optional, cast

from agent_framework import (
    ChatMessage,
    GroupChatBuilder,
    Role,
    WorkflowOutputEvent,
)
# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIResponsesClient

from src.services.agent_service import (
    create_responses_client,
    create_esg_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)


class WorkflowService:
    """Serviço para gerenciar workflows de orquestração"""

    def __init__(self):
        self._responses_client: Optional[AzureOpenAIResponsesClient] = None
        self._supervisor = None
        self._agents = {}
        self._workflow = None
        # Armazena histórico de threads: {thread_id: [ChatMessage, ...]}
        self._threads: Dict[str, List[ChatMessage]] = {}

    def _get_responses_client(self) -> AzureOpenAIResponsesClient:
        """Obtém ou cria o cliente Azure OpenAI Responses"""
        if self._responses_client is None:
            self._responses_client = create_responses_client()
        return self._responses_client

    def _get_agents(self):
        """Obtém ou cria os agentes (reutilizáveis entre execuções)"""
        if self._supervisor is None:
            responses_client = self._get_responses_client()

            # Cria o Supervisor como orquestrador
            self._supervisor = create_supervisor_agent(responses_client)

            # Cria os agentes especializados (cada agente tem seu índice fixo no código)
            self._agents = {
                "Agente_SSMA": create_ssma_agent(responses_client),
                "Agente_ESG": create_esg_agent(responses_client),
                "Agente_Juridico": create_juridico_agent(responses_client),
                "Agente_SNOW": create_snow_agent(responses_client),
                "Agente_GMO": create_gmo_agent(responses_client),
            }

        return self._supervisor, self._agents

    def _get_or_create_workflow(self):
        """Obtém ou cria uma instância do workflow (reutilizável)"""
        if self._workflow is None:
            supervisor, agents = self._get_agents()

            self._workflow = (
                GroupChatBuilder()
                .with_orchestrator(orchestrator=lambda: supervisor)
                .participants(list(agents.values()))
                .build()
            )

        return self._workflow

    def _prepare_messages(
        self, user_query: str, thread_id: Optional[str] = None
    ) -> tuple[List[ChatMessage], str]:
        """
        Prepara mensagens para o workflow e gerencia threads.
        
        Returns:
            Tuple com (mensagens, thread_id)
        """
        # Obtém ou cria thread
        if thread_id and thread_id in self._threads:
            thread_history = self._threads[thread_id]
            thread_id_used = thread_id
        else:
            thread_id_used = thread_id or str(uuid.uuid4())
            thread_history = []
            self._threads[thread_id_used] = []

        # Prepara mensagens
        user_msg = ChatMessage(role=Role.USER, text=user_query)
        messages = thread_history + [user_msg] if thread_history else [user_msg]

        return messages, thread_id_used

    def get_workflow_and_messages(
        self, user_query: str, thread_id: Optional[str] = None
    ) -> tuple:
        """
        Retorna workflow e mensagens preparadas para uso em streaming.
        """
        workflow = self._get_or_create_workflow()
        messages, thread_id_used = self._prepare_messages(user_query, thread_id)
        return workflow, messages, thread_id_used

    def update_thread(self, thread_id: str, conversation: List[ChatMessage]) -> None:
        """Atualiza o histórico de uma thread"""
        self._threads[thread_id] = conversation

    async def run_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> tuple[List[ChatMessage], str]:
        """
        Executa o workflow e retorna a conversa final e thread_id
        """
        workflow = self._get_or_create_workflow()
        messages, thread_id_used = self._prepare_messages(user_query, thread_id)

        # Processa eventos até receber WorkflowOutputEvent
        async for event in workflow.run_stream(messages):
            if isinstance(event, WorkflowOutputEvent):
                final_conversation = cast(List[ChatMessage], event.data)
                self._threads[thread_id_used] = final_conversation
                return final_conversation, thread_id_used

        return [], thread_id_used


# Instância singleton do serviço
workflow_service = WorkflowService()
