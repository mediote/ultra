"""
Workflow de orquestração GroupChat - Execução com streaming SSE.

Este módulo contém a lógica de execução do workflow com streaming,
incluindo geração de eventos SSE em tempo real.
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

from src.maf.tools.search_vector_index import (
    clear_search_results,
    get_collected_search_results,
)
from src.maf.workflows.group_chat.groupchat_workflow import GroupChatWorkflow

logger = logging.getLogger(__name__)


def _extract_usage_from_contents(contents) -> Optional[UsageDetails]:
    """Extrai UsageDetails de uma lista de Content objects."""
    for content in contents or []:
        if getattr(content, "type", None) == "usage":
            ud = getattr(content, "usage_details", None)
            if ud:
                return ud
    return None


class GroupChatWorkflowStream(GroupChatWorkflow):
    """
    Workflow de orquestração GroupChat para execução com streaming SSE.

    Herda a lógica de orquestração e adiciona a lógica de execução
    com streaming em tempo real via Server-Sent Events.
    """

    async def stream_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Executa o workflow com streaming SSE.

        Args:
            user_query: Mensagem do usuário para processar.
            thread_id: ID da thread para continuar conversa (opcional).

        Yields:
            Dicionários com 'event' e 'data' para cada evento SSE:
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

        Args:
            conversation: Lista de mensagens da conversa.

        Returns:
            Tupla (texto, author_name) ou ("", None) se não encontrar.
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
        """
        Constrói citações a partir dos resultados de busca.

        Args:
            search_results: Lista de dicionários com resultados de busca.

        Returns:
            Lista de dicionários com informações de citações.
        """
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
