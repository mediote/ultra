"""
Serviço de orquestração de workflows
"""

import uuid
from typing import AsyncIterator, Dict, List, Optional, cast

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
        # Armazena threads em memória: {thread_id: {"messages": [...]}}
        self._threads: Dict[str, Dict[str, List[ChatMessage]]] = {}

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

            def termination_condition(messages):
                """
                Termina quando o supervisor diz TERMINATE
                e não há nova mensagem do usuário
                """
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
                        # Verifica se há mensagem do usuário ANTES da última
                        # mensagem do supervisor. Se houver, não deve terminar
                        # (o usuário fez uma nova pergunta)
                        if len(messages) >= 2:
                            # Pega a mensagem antes da última (que é do supervisor)
                            message_before_supervisor = messages[-2]
                            role = getattr(
                                message_before_supervisor, "role", None
                            )
                            if role == Role.USER:
                                # Há mensagem do usuário antes do supervisor
                                # terminar. Isso significa nova pergunta.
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
                    non_supervisor = [
                        a for a in assistants if a and a != "Supervisor"
                    ]
                    if len(non_supervisor) >= 3:
                        # Verifica se o mesmo agente não-supervisor aparece
                        # 3 vezes seguidas
                        for i in range(len(non_supervisor) - 2):
                            if (
                                non_supervisor[i]
                                == non_supervisor[i + 1]
                                == non_supervisor[i + 2]
                            ):
                                return True

                return False

            self._workflow = (
                GroupChatBuilder()
                .with_orchestrator(orchestrator=lambda: supervisor)
                .participants(list(agents.values()))
                .with_termination_condition(termination_condition)
                .build()
            )

        return self._workflow

    def _get_or_create_thread(
        self, thread_id: Optional[str] = None
    ) -> Dict[str, List[ChatMessage]]:
        """
        Obtém uma thread existente ou cria uma nova.
        Retorna um dicionário com o histórico de mensagens.
        """
        if thread_id and thread_id in self._threads:
            return self._threads[thread_id]

        # Cria nova thread (histórico vazio)
        new_thread_id = thread_id or str(uuid.uuid4())
        new_thread = {"messages": []}
        self._threads[new_thread_id] = new_thread
        return new_thread

    def _requires_history(self, user_query: str) -> bool:
        """
        Detecta se a pergunta do usuário requer acesso ao histórico da conversa.

        Returns:
            True se a pergunta requer histórico, False caso contrário
        """
        query_lower = user_query.lower().strip()

        # Padrões que indicam necessidade de histórico (mais específicos)
        history_patterns = [
            # Referências temporais
            "antes", "anterior", "primeiro", "último", "última", "primeira",
            # Referências a perguntas anteriores
            "perguntei", "perguntou", "pergunta que", "pergunta anterior",
            # Referências a conversas anteriores
            "disse", "falei", "falamos", "conversamos", "mencionou",
            "mencionei", "conversa anterior", "conversa passada", "histórico",
            # Referências a tópicos anteriores
            "sobre isso", "sobre aquilo", "sobre o que", "referente",
            "relacionado", "o que foi", "qual foi", "quando perguntei",
            "onde perguntei",
            # Memória/lembrança
            "lembra", "lembrar", "recordar", "você lembra",
            # Pronomes demonstrativos em contexto de referência
            "isso que", "aquilo que", "o que eu", "qual eu",
        ]

        # Verifica se algum padrão está presente na query
        return any(pattern in query_lower for pattern in history_patterns)

    async def run_workflow(
        self,
        user_query: str,
        author_name: Optional[str] = None,
        thread_id: Optional[str] = None,
    ) -> tuple[List[ChatMessage], str]:
        """
        Executa o workflow e retorna a conversa final e thread_id

        Returns:
            Tuple com (conversation, thread_id)
        """
        workflow = self._get_or_create_workflow()
        thread_data = self._get_or_create_thread(thread_id)
        final_conversation: List[ChatMessage] = []

        # Prepara a mensagem do usuário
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
        else:
            user_msg = ChatMessage(role=Role.USER, text=user_query)

        # Passa histórico apenas se a pergunta do usuário exigir acesso
        # Isso evita passar histórico desnecessariamente e reduz risco
        # de duplicatas
        requires_history = (
            thread_id
            and thread_data["messages"]
            and self._requires_history(user_query)
        )
        if requires_history:
            # Filtra apenas mensagens do usuário do histórico e cria novas
            # instâncias
            user_messages_from_history = []
            for msg in thread_data["messages"]:
                if getattr(msg, "role", None) == Role.USER:
                    # Cria nova instância para evitar IDs duplicados
                    new_msg = ChatMessage(
                        role=Role.USER,
                        text=getattr(msg, "text", str(msg)),
                        author_name=getattr(msg, "author_name", None),
                    )
                    user_messages_from_history.append(new_msg)
            query_messages = user_messages_from_history + [user_msg]
        else:
            # Passa apenas a nova mensagem se não requer histórico
            query_messages = [user_msg]

        # Processa todos os eventos até receber WorkflowOutputEvent
        async for event in workflow.run_stream(query_messages):
            if isinstance(event, WorkflowOutputEvent):
                # Evento final com todas as mensagens da conversa
                final_conversation = cast(List[ChatMessage], event.data)
                # Atualiza o histórico da thread com todas as mensagens da conversa
                thread_data["messages"] = final_conversation
                break

        # Obtém o thread_id da thread atual
        if thread_id:
            thread_id_used = thread_id
        else:
            thread_id_used = [
                k for k, v in self._threads.items() if v == thread_data
            ][0]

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
            author_name: Nome do autor (opcional)
            thread_id: ID da thread para continuar conversa (opcional)

        Yields:
            Eventos do workflow (AgentRunUpdateEvent, WorkflowOutputEvent, etc)
        """
        workflow = self._get_or_create_workflow()
        thread_data = self._get_or_create_thread(thread_id)

        # Prepara a mensagem do usuário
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
        else:
            user_msg = ChatMessage(role=Role.USER, text=user_query)

        # Passa histórico apenas se a pergunta do usuário exigir acesso ao histórico
        if thread_id and thread_data["messages"] and self._requires_history(user_query):
            # Filtra apenas mensagens do usuário do histórico e cria novas instâncias
            user_messages_from_history = []
            for msg in thread_data["messages"]:
                if getattr(msg, "role", None) == Role.USER:
                    # Cria nova instância para evitar IDs duplicados
                    new_msg = ChatMessage(
                        role=Role.USER,
                        text=getattr(msg, "text", str(msg)),
                        author_name=getattr(msg, "author_name", None),
                    )
                    user_messages_from_history.append(new_msg)
            query_messages = user_messages_from_history + [user_msg]
        else:
            # Passa apenas a nova mensagem se não requer histórico
            query_messages = [user_msg]

        async for event in workflow.run_stream(query_messages):
            if isinstance(event, WorkflowOutputEvent):
                # Atualiza o histórico da thread quando o workflow termina
                final_conversation = cast(List[ChatMessage], event.data)
                thread_data["messages"] = final_conversation
            yield event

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
