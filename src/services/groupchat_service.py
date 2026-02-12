"""
Serviço de orquestração de workflows GroupChat
"""

import asyncio
import logging
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional, cast

from agent_framework import (
    AgentResponse,
    AgentResponseUpdate,
    Message,
    UsageDetails,
    add_usage_details,
)

# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIChatClient
from agent_framework.orchestrations import GroupChatBuilder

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
from src.tools.search_vector_index import (
    clear_search_results,
    get_collected_search_results,
)


def _extract_usage_from_contents(contents) -> Optional[UsageDetails]:
    """Extrai UsageDetails de uma lista de Content objects."""
    for content in contents or []:
        if getattr(content, "type", None) == "usage":
            ud = getattr(content, "usage_details", None)
            if ud:
                return ud
    return None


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
            self._workflow = GroupChatBuilder(
                participants=list(agents.values()),
                orchestrator_agent=supervisor,
            ).build()
        return self._workflow

    async def run_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> tuple[List[Message], str, Dict[str, int], List[Dict[str, Any]]]:
        """
        Executa o workflow e retorna a conversa final com informações de uso.

        Returns:
            Tuple de (mensagens, thread_id, usage_dict, search_results)
            usage_dict contém input_token_count e output_token_count se disponíveis
            search_results contém os resultados de busca para citações
        """
        workflow = self._get_or_create_workflow()
        thread_id_used = thread_id or str(uuid.uuid4())
        total_usage: Optional[UsageDetails] = None
        conversation: List[Message] = []

        # Limpa resultados de busca anteriores
        clear_search_results()

        # Executa o workflow com streaming para capturar eventos intermediários
        try:
            stream = workflow.run(user_query, stream=True)
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Erro ao iniciar workflow: {error_msg}. "
                f"Query: {user_query[:100]}..."
            )
            # Se o erro é sobre next_speaker, fornece contexto adicional
            if "next_speaker" in error_msg.lower():
                logger.error(
                    "Erro relacionado a NEXT_SPEAKER - o supervisor pode não estar "
                    "retornando NEXT_SPEAKER corretamente. Verifique o prompt do orquestrador."
                )
            raise

        async for event in stream:
            event_type = getattr(event, "type", None)
            event_data = getattr(event, "data", None)
            executor_id = getattr(event, "executor_id", None)

            # --- Captura usage de vários tipos de evento ---

            if event_type == "executor_completed" and isinstance(event_data, list):
                # executor_completed contém lista de AgentResponseUpdate
                # O último item geralmente tem Content(type="usage")
                for item in event_data:
                    # AgentResponseUpdate com Content(type="usage")
                    if isinstance(item, AgentResponseUpdate):
                        ud = _extract_usage_from_contents(
                            getattr(item, "contents", None)
                        )
                        if ud:
                            total_usage = add_usage_details(total_usage, ud)
                            logger.info(
                                f"[USAGE] executor_completed de '{executor_id}': "
                                f"input={ud.get('input_token_count', 0)}, "
                                f"output={ud.get('output_token_count', 0)}"
                            )

            elif event_type == "data":
                # AgentResponse com usage_details direto
                if isinstance(event_data, AgentResponse):
                    ud = getattr(event_data, "usage_details", None)
                    if ud:
                        total_usage = add_usage_details(total_usage, ud)
                        logger.info(
                            f"[USAGE] AgentResponse de '{executor_id}': "
                            f"input={ud.get('input_token_count', 0)}, "
                            f"output={ud.get('output_token_count', 0)}"
                        )
                # AgentResponseUpdate com Content(type="usage")
                elif isinstance(event_data, AgentResponseUpdate):
                    ud = _extract_usage_from_contents(
                        getattr(event_data, "contents", None)
                    )
                    if ud:
                        total_usage = add_usage_details(total_usage, ud)
                        logger.info(
                            f"[USAGE] AgentResponseUpdate de '{executor_id}': "
                            f"input={ud.get('input_token_count', 0)}, "
                            f"output={ud.get('output_token_count', 0)}"
                        )

            elif event_type == "output":
                # Evento final: contém a conversa completa
                if isinstance(event_data, list):
                    conversation = cast(List[Message], event_data)
                    logger.info(
                        f"Workflow concluído. Total de mensagens: {len(conversation)}"
                    )
            
            # Log de eventos para debug
            if event_type in ("error", "exception"):
                logger.error(
                    f"Evento de erro no workflow: type={event_type}, "
                    f"executor_id={executor_id}, data={event_data}"
                )

        # Converte UsageDetails acumulado para dict
        usage_dict: Dict[str, int] = {}
        if total_usage:
            try:
                usage_dict = {
                    "input_token_count": (total_usage.get("input_token_count", 0) or 0),
                    "output_token_count": (
                        total_usage.get("output_token_count", 0) or 0
                    ),
                    "total_token_count": (total_usage.get("total_token_count", 0) or 0),
                }
            except Exception as e:
                logger.warning(f"Erro ao converter usage para dict: {e}")
                usage_dict = {}

        # Se total_token_count não veio, calcula
        if usage_dict.get("total_token_count", 0) == 0 and (
            usage_dict.get("input_token_count", 0) > 0
            or usage_dict.get("output_token_count", 0) > 0
        ):
            usage_dict["total_token_count"] = usage_dict.get(
                "input_token_count", 0
            ) + usage_dict.get("output_token_count", 0)

        # Coleta resultados de busca para citações
        search_results = get_collected_search_results()
        logger.info(
            f"[USAGE] Total acumulado: {usage_dict} | "
            f"[SEARCH] {len(search_results)} resultados coletados para citações"
        )
        return conversation, thread_id_used, usage_dict, search_results

    async def stream_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Executa o workflow com streaming SSE.
        Yields dicts com event type e data para cada chunk de texto.

        Eventos emitidos:
        - thread_id: ID da thread para continuar a conversa
        - author: Nome do agente que está respondendo
        - chunk: Chunk de texto da resposta
        - annotations: Citações/referências dos documentos consultados
        - usage: Informações de uso de tokens
        - done: Indica que o streaming foi concluído
        - error: Indica um erro durante a execução
        """
        workflow = self._get_or_create_workflow()
        thread_id_used = thread_id or str(uuid.uuid4())
        total_usage: Optional[UsageDetails] = None
        conversation: List[Message] = []
        streamed_text = ""
        last_author: Optional[str] = None

        # Envia thread_id imediatamente
        yield {"event": "thread_id", "data": {"thread_id": thread_id_used}}

        # Limpa resultados de busca anteriores
        clear_search_results()

        try:
            stream = workflow.run(user_query, stream=True)
        except Exception as e:
            error_msg = str(e)
            logger.error(
                f"Erro ao iniciar workflow stream: {error_msg}. "
                f"Query: {user_query[:100]}..."
            )
            yield {"event": "error", "data": {"message": error_msg}}
            return

        async for event in stream:
            event_type = getattr(event, "type", None)
            event_data = getattr(event, "data", None)
            executor_id = getattr(event, "executor_id", None)

            if event_type == "data":
                if isinstance(event_data, AgentResponseUpdate):
                    for content in getattr(event_data, "contents", []) or []:
                        content_type = getattr(content, "type", None)
                        if content_type == "text":
                            text = getattr(content, "text", "") or ""
                            if (
                                text
                                and executor_id
                                and executor_id != "Agent_Orquestrador"
                            ):
                                if executor_id != last_author:
                                    last_author = executor_id
                                    yield {
                                        "event": "author",
                                        "data": {"author_name": executor_id},
                                    }
                                streamed_text += text
                                yield {"event": "chunk", "data": {"text": text}}
                        elif content_type == "usage":
                            ud = getattr(content, "usage_details", None)
                            if ud:
                                total_usage = add_usage_details(
                                    total_usage, ud
                                )
                elif isinstance(event_data, AgentResponse):
                    ud = getattr(event_data, "usage_details", None)
                    if ud:
                        total_usage = add_usage_details(total_usage, ud)

            elif event_type == "executor_completed" and isinstance(
                event_data, list
            ):
                for item in event_data:
                    if isinstance(item, AgentResponseUpdate):
                        ud = _extract_usage_from_contents(
                            getattr(item, "contents", None)
                        )
                        if ud:
                            total_usage = add_usage_details(total_usage, ud)

            elif event_type == "output":
                if isinstance(event_data, list):
                    conversation = cast(List[Message], event_data)
                    logger.info(
                        f"Stream workflow concluído. "
                        f"Total de mensagens: {len(conversation)}"
                    )

            elif event_type in ("error", "exception"):
                logger.error(
                    f"Evento de erro no workflow stream: type={event_type}, "
                    f"executor_id={executor_id}, data={event_data}"
                )
                yield {"event": "error", "data": {"message": str(event_data)}}

        # Fallback: se nenhum texto foi streamado, extrai da conversa
        if not streamed_text and conversation:
            logger.info(
                "Nenhum texto streamado via eventos. "
                "Usando fallback da conversa final."
            )
            fallback_text, fallback_author = (
                self._extract_response_from_conversation(conversation)
            )
            if fallback_text:
                if fallback_author:
                    yield {
                        "event": "author",
                        "data": {"author_name": fallback_author},
                    }
                # Envia texto em chunks para efeito de digitação
                chunk_size = 20
                for i in range(0, len(fallback_text), chunk_size):
                    yield {
                        "event": "chunk",
                        "data": {
                            "text": fallback_text[i : i + chunk_size]
                        },
                    }
                    await asyncio.sleep(0.01)

        # Converte usage acumulado
        usage_dict: Dict[str, int] = {}
        if total_usage:
            try:
                usage_dict = {
                    "input_token_count": (
                        total_usage.get("input_token_count", 0) or 0
                    ),
                    "output_token_count": (
                        total_usage.get("output_token_count", 0) or 0
                    ),
                    "total_token_count": (
                        total_usage.get("total_token_count", 0) or 0
                    ),
                }
            except Exception as e:
                logger.warning(
                    f"Erro ao converter usage para dict no stream: {e}"
                )

        if usage_dict.get("total_token_count", 0) == 0 and (
            usage_dict.get("input_token_count", 0) > 0
            or usage_dict.get("output_token_count", 0) > 0
        ):
            usage_dict["total_token_count"] = usage_dict.get(
                "input_token_count", 0
            ) + usage_dict.get("output_token_count", 0)

        # Envia uso de tokens
        yield {
            "event": "usage",
            "data": {
                "prompt_tokens": usage_dict.get("input_token_count", 0),
                "completion_tokens": usage_dict.get("output_token_count", 0),
                "total_tokens": usage_dict.get("total_token_count", 0),
            },
        }

        # Envia anotações (citações)
        search_results = get_collected_search_results()
        if search_results:
            annotations = self._build_annotations(search_results)
            if annotations:
                yield {
                    "event": "annotations",
                    "data": {"annotations": annotations},
                }

        logger.info(
            f"[STREAM] Concluído. Texto streamado: {len(streamed_text)} chars, "
            f"Usage: {usage_dict}, "
            f"Search results: {len(search_results)}"
        )

        yield {"event": "done", "data": {}}

    @staticmethod
    def _extract_response_from_conversation(
        conversation: List[Message],
    ) -> tuple[str, Optional[str]]:
        """
        Extrai texto e author_name da conversa final (fallback para streaming).
        Prioriza agentes especializados sobre o Agent_Orquestrador.
        """
        for msg in reversed(conversation):
            role = str(getattr(msg, "role", ""))
            author_name = getattr(msg, "author_name", None)
            text = getattr(msg, "text", "")

            if role in ("tool", "user"):
                continue
            if not text or text.strip().startswith("{"):
                continue
            if author_name == "Agent_Orquestrador" and (
                "terminated" in text.lower() or "terminate" in text.lower()
            ):
                continue

            if author_name != "Agent_Orquestrador":
                return text, author_name

        # Fallback para qualquer mensagem não vazia
        for msg in reversed(conversation):
            text = getattr(msg, "text", "")
            if text and not text.strip().startswith("{"):
                return text, getattr(msg, "author_name", None)

        return "", None

    @staticmethod
    def _build_annotations(search_results: list[dict]) -> list[dict]:
        """Constrói citações a partir dos resultados de busca."""
        annotations: list[dict] = []
        seen_titles: set[str] = set()

        for item in search_results:
            if not isinstance(item, dict):
                continue
            title = (item.get("title") or "").strip()
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)
            content_text = (item.get("content") or "").strip()
            snippet = (
                content_text[:200] + "..."
                if len(content_text) > 200
                else content_text
            )
            annotations.append(
                {
                    "type": "file_citation",
                    "title": title,
                    "snippet": snippet,
                }
            )
        return annotations


# Instância singleton do serviço
groupchat_service = GroupChatService()
