"""
Workflow de orquestração GroupChat - Execução normal (não-streaming).

Este módulo contém a lógica de execução do workflow com retorno completo,
incluindo captura de usage, conversa e resultados de busca.
"""

import logging
import uuid
from typing import Any, Dict, List, Optional, cast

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


class GroupChatWorkflowRun(GroupChatWorkflow):
    """
    Workflow de orquestração GroupChat para execução normal (não-streaming).

    Herda a lógica de orquestração e adiciona a lógica de execução
    com retorno completo da conversa, usage e resultados de busca.
    """

    async def run_workflow(
        self,
        user_query: str,
        thread_id: Optional[str] = None,
    ) -> tuple[List[Message], str, Dict[str, int], List[Dict[str, Any]]]:
        """
        Executa o workflow e retorna a conversa final com informações de uso.

        Args:
            user_query: Mensagem do usuário para processar.
            thread_id: ID da thread para continuar conversa (opcional).

        Returns:
            Tuple de (mensagens, thread_id, usage_dict, search_results)
            - mensagens: Lista de mensagens da conversa completa
            - thread_id: ID da thread usado
            - usage_dict: Dicionário com input_token_count, output_token_count, total_token_count
            - search_results: Lista de resultados de busca para citações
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
