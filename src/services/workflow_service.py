"""
Serviço de orquestração de workflows
"""

from typing import AsyncIterator, List, Optional, cast

from agent_framework import (
    AgentRunUpdateEvent,
    ChatMessage,
    GroupChatBuilder,
    Role,
    WorkflowOutputEvent,
)
from agent_framework.azure import AzureOpenAIChatClient

from src.services.agent_service import (
    create_chat_client,
    create_esg_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)


class WorkflowService:
    """Serviço para gerenciar workflows de orquestração"""

    def __init__(self):
        self._chat_client: Optional[AzureOpenAIChatClient] = None
        self._supervisor = None
        self._agents = {}

    def _get_chat_client(self) -> AzureOpenAIChatClient:
        """Obtém ou cria o cliente de chat"""
        if self._chat_client is None:
            self._chat_client = create_chat_client()
        return self._chat_client

    def _get_agents(self):
        """Obtém ou cria os agentes (reutilizáveis entre execuções)"""
        if self._supervisor is None:
            chat_client = self._get_chat_client()

            # Cria o Supervisor como orquestrador
            self._supervisor = create_supervisor_agent(chat_client)

            # Cria os agentes especializados
            self._agents = {
                "Agente_SSMA": create_ssma_agent(chat_client),
                "Agente_ESG": create_esg_agent(chat_client),
                "Agente_Juridico": create_juridico_agent(chat_client),
                "Agente_SNOW": create_snow_agent(chat_client),
            }

        return self._supervisor, self._agents

    def _create_workflow(self):
        """Cria uma nova instância do workflow para cada execução"""
        supervisor, agents = self._get_agents()

        def termination_condition(messages):
            """Termina quando o supervisor diz TERMINATE e não há nova mensagem do usuário"""
            if len(messages) < 2:
                return False

            # Verifica se o supervisor disse TERMINATE na última mensagem
            last_message = messages[-1]
            if (
                getattr(last_message, "author_name", None) == "Supervisor"
                and hasattr(last_message, "text")
            ):
                text = getattr(last_message, "text", "")
                if "NEXT_SPEAKER: TERMINATE" in text:
                    # Verifica se há uma mensagem do usuário ANTES da última mensagem do supervisor
                    # Se houver, não deve terminar (o usuário fez uma nova pergunta)
                    if len(messages) >= 2:
                        # Pega a mensagem antes da última (que é do supervisor)
                        message_before_supervisor = messages[-2]
                        if getattr(message_before_supervisor, "role", None) == Role.USER:
                            # Há uma mensagem do usuário antes do supervisor terminar
                            # Isso significa que o usuário fez uma nova pergunta
                            return False
                    
                    # Não há mensagem do usuário antes do supervisor terminar
                    # Pode terminar
                    return True

            # Detecta loop: mesmo agente especializado 3+ vezes seguidas
            assistants = [
                getattr(msg, "author_name", None)
                for msg in messages[-7:]
                if getattr(msg, "role", None) == Role.ASSISTANT
            ]

            if len(assistants) >= 3:
                non_supervisor = [a for a in assistants if a and a != "Supervisor"]
                if len(non_supervisor) >= 3:
                    # Verifica se o mesmo agente não-supervisor aparece 3 vezes seguidas
                    for i in range(len(non_supervisor) - 2):
                        if (
                            non_supervisor[i]
                            == non_supervisor[i + 1]
                            == non_supervisor[i + 2]
                        ):
                            return True

            return False

        workflow = (
            GroupChatBuilder()
            .with_orchestrator(orchestrator=lambda: supervisor)
            .participants(list(agents.values()))
            .with_termination_condition(termination_condition)
            .build()
        )

        return workflow

    async def run_workflow(
        self, user_query: str, author_name: Optional[str] = None
    ) -> List[ChatMessage]:
        """Executa o workflow e retorna a conversa final"""
        workflow = self._create_workflow()
        final_conversation: List[ChatMessage] = []

        # Se author_name foi fornecido, cria ChatMessage com author_name
        # Sanitiza author_name: remove espaços e caracteres inválidos (padrão: ^[^\s<|\\/>]+$)
        if author_name:
            sanitized_name = (
                author_name.replace(" ", "_")
                .replace("<", "")
                .replace("|", "")
                .replace("\\", "")
                .replace("/", "")
                .replace(">", "")
            )
            user_msg = ChatMessage(
                role=Role.USER, text=user_query, author_name=sanitized_name
            )
            query = user_msg
        else:
            query = user_query

        # Processa todos os eventos até receber WorkflowOutputEvent
        # Aguarda TODOS os eventos, incluindo o supervisor terminar
        async for event in workflow.run_stream(query):
            if isinstance(event, WorkflowOutputEvent):
                # Evento final com todas as mensagens da conversa
                final_conversation = cast(List[ChatMessage], event.data)
                break

        return final_conversation

    async def run_workflow_stream(
        self, user_query: str, author_name: Optional[str] = None
    ) -> AsyncIterator:
        """
        Executa o workflow com streaming de eventos

        Args:
            user_query: Mensagem do usuário
            author_name: Nome do autor (opcional)

        Yields:
            Eventos do workflow (AgentRunUpdateEvent, WorkflowOutputEvent, etc)
        """
        # Cria um novo workflow para cada execução
        workflow = self._create_workflow()

        # Se author_name foi fornecido, cria ChatMessage com author_name
        # Sanitiza author_name: remove espaços e caracteres inválidos (padrão: ^[^\s<|\\/>]+$)
        if author_name:
            sanitized_name = (
                author_name.replace(" ", "_")
                .replace("<", "")
                .replace("|", "")
                .replace("\\", "")
                .replace("/", "")
                .replace(">", "")
            )
            query = ChatMessage(
                role=Role.USER, text=user_query, author_name=sanitized_name
            )
        else:
            query = user_query

        async for event in workflow.run_stream(query):
            yield event

    def get_agents_info(self) -> dict:
        """Retorna informações sobre os agentes disponíveis"""
        supervisor, agents = self._get_agents()

        agents_info = {
            "Supervisor": {
                "name": supervisor.name,
                "description": supervisor.description,
            }
        }

        for name, agent in agents.items():
            agents_info[name] = {
                "name": agent.name,
                "description": agent.description,
            }

        return agents_info

    def get_workflow_info(self) -> dict:
        """Retorna informações sobre o workflow"""
        _, agents = self._get_agents()

        return {
            "name": "ultragaz_workflow",
            "description": "Workflow de orquestração Ultragaz com Supervisor e agentes especializados",
            "agents": ["Supervisor"] + list(agents.keys()),
        }


# Instância singleton do serviço
workflow_service = WorkflowService()
