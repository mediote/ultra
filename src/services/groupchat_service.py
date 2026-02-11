"""
Serviço de orquestração de workflows GroupChat
"""

import logging
import uuid
from typing import Dict, List, Optional, cast

from agent_framework import (
    AgentRunEvent,
    AgentRunUpdateEvent,
    ChatMessage,
    GroupChatBuilder,
    Role,
    UsageDetails,
    WorkflowOutputEvent,
    add_usage_details,
)

# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIChatClient

logger = logging.getLogger(__name__)

from src.services.agent_service import (
    create_chat_client,
    create_esg_agent,
    create_geral_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)


class GroupChatService:
    """Serviço para gerenciar workflows de GroupChat"""

    def __init__(self):
        self._chat_client: Optional[AzureOpenAIChatClient] = None
        self._supervisor = None
        self._agents = {}
        self._workflow = None

    def _get_chat_client(self) -> AzureOpenAIChatClient:
        """Obtém ou cria o cliente Azure OpenAI Chat"""
        if self._chat_client is None:
            self._chat_client = create_chat_client()
        return self._chat_client

    def _get_agents(self):
        """Obtém ou cria os agentes"""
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
    ) -> tuple[List[ChatMessage], str, Dict[str, int]]:
        """
        Executa o workflow e retorna a conversa final com informações de uso.

        Returns:
            Tuple de (mensagens, thread_id, usage_dict)
            usage_dict contém input_token_count e output_token_count se disponíveis
        """
        workflow = self._get_or_create_workflow()
        thread_id_used = thread_id or str(uuid.uuid4())
        messages = [ChatMessage(role=Role.USER, text=user_query)]
        total_usage: Optional[UsageDetails] = None

        async for event in workflow.run_stream(messages):
            # Captura usage de AgentRunUpdateEvent (streaming updates)
            # O usage vem como Content(type="usage") dentro dos updates de streaming
            if isinstance(event, AgentRunUpdateEvent):
                update = event.data
                for content in getattr(update, "contents", []):
                    if getattr(content, "type", None) == "usage":
                        ud = getattr(content, "usage_details", None)
                        if ud:
                            total_usage = add_usage_details(total_usage, ud)
                            logger.debug(
                                f"Usage capturado de AgentRunUpdateEvent: {ud}"
                            )

            # Captura usage de AgentRunEvent.data (AgentResponse) - fallback
            elif isinstance(event, AgentRunEvent):
                agent_response = event.data
                if (
                    hasattr(agent_response, "usage_details")
                    and agent_response.usage_details
                ):
                    total_usage = add_usage_details(
                        total_usage, agent_response.usage_details
                    )

            if isinstance(event, WorkflowOutputEvent):
                conversation = cast(List[ChatMessage], event.data)

                # Escaneia contents das mensagens finais para Content com type="usage" (fallback)
                for msg in conversation:
                    for content in getattr(msg, "contents", []):
                        if getattr(content, "type", None) == "usage":
                            ud = getattr(content, "usage_details", None)
                            if ud:
                                total_usage = add_usage_details(total_usage, ud)

                # Converte UsageDetails acumulado para dict
                usage_dict: Dict[str, int] = {}
                if total_usage:
                    try:
                        # UsageDetails é um TypedDict (subclass de dict)
                        if isinstance(total_usage, dict):
                            usage_dict = {
                                "input_token_count": total_usage.get(
                                    "input_token_count", 0
                                )
                                or 0,
                                "output_token_count": total_usage.get(
                                    "output_token_count", 0
                                )
                                or 0,
                                "total_token_count": total_usage.get(
                                    "total_token_count", 0
                                )
                                or 0,
                            }
                        else:
                            usage_dict = {
                                "input_token_count": getattr(
                                    total_usage, "input_token_count", 0
                                )
                                or 0,
                                "output_token_count": getattr(
                                    total_usage, "output_token_count", 0
                                )
                                or 0,
                                "total_token_count": getattr(
                                    total_usage, "total_token_count", 0
                                )
                                or 0,
                            }
                    except Exception as e:
                        logger.warning(f"Erro ao converter usage para dict: {e}")
                        usage_dict = {}

                logger.info(f"Usage total acumulado: {usage_dict}")
                return conversation, thread_id_used, usage_dict

        return [], thread_id_used, {}


# Instância singleton do serviço
groupchat_service = GroupChatService()
