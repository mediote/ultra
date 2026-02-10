"""
Serviço de orquestração de workflows
"""

import asyncio
import logging
from typing import AsyncIterator, List, Optional, cast

from agent_framework import (
    ChatMessage,
    GroupChatBuilder,
    Role,
    WorkflowOutputEvent,
)
# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIResponsesClient
from agent_framework.exceptions import ServiceResponseException

from src.services.agent_service import (
    create_responses_client,
    create_esg_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.utils.retry import is_rate_limit_error

logger = logging.getLogger(__name__)


class WorkflowService:
    """Serviço para gerenciar workflows de orquestração"""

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

    async def run_workflow(
        self,
        user_query: str,
        author_name: Optional[str] = None,
        thread_id: Optional[str] = None,
    ) -> tuple[List[ChatMessage], str]:
        """
        Executa o workflow e retorna a conversa final e thread_id

        Args:
            user_query: Mensagem do usuário
            author_name: Nome do autor (opcional, ignorado)
            thread_id: ID da thread (opcional, ignorado - mantido para compatibilidade)

        Returns:
            Tuple com (conversation, thread_id)
        """
        workflow = self._get_or_create_workflow()
        final_conversation: List[ChatMessage] = []

        # Prepara a mensagem do usuário
        user_msg = ChatMessage(role=Role.USER, text=user_query)
        query_messages = [user_msg]

        # Processa todos os eventos até receber WorkflowOutputEvent
        # Com retry automático para erros de rate limit (429)
        max_attempts = 5
        attempt = 0
        wait_time = 2

        while attempt < max_attempts:
            try:
                async for event in workflow.run_stream(query_messages):
                    if isinstance(event, WorkflowOutputEvent):
                        # Evento final com todas as mensagens da conversa
                        final_conversation = cast(List[ChatMessage], event.data)
                        break
                # Se chegou aqui, o workflow terminou com sucesso
                break
            except ServiceResponseException as e:
                if not is_rate_limit_error(e):
                    # Não é erro de rate limit, re-raise imediatamente
                    raise

                attempt += 1
                if attempt >= max_attempts:
                    logger.error(
                        f"Rate limit persistente após {max_attempts} tentativas. "
                        f"Erro: {str(e)}"
                    )
                    raise

                logger.warning(
                    f"Rate limit detectado (tentativa {attempt}/{max_attempts}). "
                    f"Aguardando {wait_time}s antes de retry..."
                )
                await asyncio.sleep(wait_time)
                # Backoff exponencial: 2, 4, 8, 16, 32 (máximo 60)
                wait_time = min(wait_time * 2, 60)

        # Retorna thread_id vazio (não há mais gerenciamento de threads)
        thread_id_used = thread_id or ""

        return final_conversation, thread_id_used

    async def run_workflow_stream(
        self,
        user_query: str,
        author_name: Optional[str] = None,
        thread_id: Optional[str] = None,
    ) -> AsyncIterator:
        """
        Executa o workflow com streaming de eventos

        Args:
            user_query: Mensagem do usuário
            author_name: Nome do autor (opcional, ignorado)
            thread_id: ID da thread (opcional, ignorado - mantido para compatibilidade)

        Yields:
            Eventos do workflow (AgentRunUpdateEvent, WorkflowOutputEvent, etc)
        """
        workflow = self._get_or_create_workflow()

        # Prepara a mensagem do usuário
        user_msg = ChatMessage(role=Role.USER, text=user_query)
        query_messages = [user_msg]

        # Com retry automático para erros de rate limit (429)
        max_attempts = 5
        attempt = 0
        wait_time = 2

        while attempt < max_attempts:
            try:
                async for event in workflow.run_stream(query_messages):
                    yield event
                # Se chegou aqui, o gerador terminou com sucesso
                return
            except ServiceResponseException as e:
                if not is_rate_limit_error(e):
                    # Não é erro de rate limit, re-raise imediatamente
                    raise

                attempt += 1
                if attempt >= max_attempts:
                    logger.error(
                        f"Rate limit persistente após {max_attempts} tentativas. "
                        f"Erro: {str(e)}"
                    )
                    raise

                logger.warning(
                    f"Rate limit detectado durante streaming (tentativa "
                    f"{attempt}/{max_attempts}). Aguardando {wait_time}s antes "
                    f"de retry..."
                )
                await asyncio.sleep(wait_time)
                # Backoff exponencial: 2, 4, 8, 16, 32 (máximo 60)
                wait_time = min(wait_time * 2, 60)

    def get_agents_info(self) -> dict:
        """Retorna informações sobre os agentes disponíveis"""
        supervisor, agents = self._get_agents()

        # Descrições padrão para cada agente
        default_descriptions = {
            "Supervisor": (
                "Orquestrador que direciona perguntas para os agentes "
                "especializados apropriados"
            ),
            "Agente_SSMA": (
                "Agente especializado em Segurança, Saúde e Meio Ambiente. "
                "Consulta base de conhecimento corporativa via RAG."
            ),
            "Agente_ESG": (
                "Agente especializado em Environmental, Social and Governance. "
                "Consulta base de conhecimento corporativa via RAG."
            ),
            "Agente_Juridico": (
                "Agente especializado em questões legais, contratuais e "
                "de conformidade"
            ),
            "Agente_SNOW": (
                "Agente especializado em ServiceNow e processos de TI"
            ),
        }

        supervisor_desc = getattr(supervisor, "description", None)
        agents_info = {
            "Supervisor": {
                "name": supervisor.name,
                "description": (
                    supervisor_desc
                    or default_descriptions.get(
                        "Supervisor", "Agente supervisor"
                    )
                ),
            },
        }

        for name, agent in agents.items():
            agent_desc = getattr(agent, "description", None)
            agents_info[name] = {
                "name": agent.name,
                "description": (
                    agent_desc
                    or default_descriptions.get(name, f"Agente {name}")
                ),
            }

        return agents_info

    def get_workflow_info(self) -> dict:
        """Retorna informações sobre o workflow"""
        _, agents = self._get_agents()

        return {
            "name": "ultragaz_workflow",
            "description": (
                "Workflow de orquestração Ultragaz com Supervisor e "
                "agentes especializados"
            ),
            "agents": ["Supervisor"] + list(agents.keys()),
        }


# Instância singleton do serviço
workflow_service = WorkflowService()
