"""
Rotas de orquestração de workflows
"""

import logging

from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter, HTTPException, status

from src.core.auth import require_auth
from src.schemas.schemas import (
    AnnotationInfo,
    UsageInfo,
    WorkflowRequest,
    WorkflowResponse,
)
from src.services.groupchat_service import groupchat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflow", tags=["workflow"])


def _extract_citations_from_conversation(conversation) -> list[dict]:
    """
    Extrai citações dos resultados de busca (function_result) do TURN ATUAL.

    O agent_framework não adiciona annotations automaticamente para custom tools
    (@tool). As citações são construídas a partir dos resultados de busca
    contidos nos Content(type="function_result") das mensagens.

    Apenas mensagens após a ÚLTIMA mensagem do usuário são consideradas,
    para evitar retornar citações de turns anteriores.

    Returns:
        Lista de dicts com informações das citações (deduplicado por título)
    """
    # Encontra o índice da última mensagem do usuário (início do turn atual)
    last_user_idx = -1
    for idx, msg in enumerate(conversation):
        role = str(getattr(msg, "role", ""))
        if role == "user":
            last_user_idx = idx

    # Só processa mensagens do turn atual (após a última mensagem do usuário)
    current_turn_messages = (
        conversation[last_user_idx + 1 :] if last_user_idx >= 0 else conversation
    )

    citations = []
    seen_titles = set()

    for msg in current_turn_messages:
        contents = getattr(msg, "contents", []) or []
        for content in contents:
            if getattr(content, "type", None) != "function_result":
                continue

            # O resultado da tool de busca está no atributo 'result'
            result = getattr(content, "result", None)
            if not result:
                continue

            # result pode ser uma string JSON ou uma lista de dicts
            search_results = result
            if isinstance(result, str):
                try:
                    import json

                    search_results = json.loads(result)
                except (json.JSONDecodeError, TypeError):
                    continue

            if not isinstance(search_results, list):
                continue

            for item in search_results:
                if not isinstance(item, dict):
                    continue

                title = item.get("title", "").strip()
                content_text = item.get("content", "").strip()

                if not title or title in seen_titles:
                    continue

                seen_titles.add(title)

                # Cria um snippet do conteúdo (primeiros 200 caracteres)
                snippet = (
                    content_text[:200] + "..."
                    if len(content_text) > 200
                    else content_text
                )

                citations.append(
                    {
                        "type": "file_citation",
                        "title": title,
                        "url": None,
                        "file_id": None,
                        "snippet": snippet,
                        "start_index": None,
                        "end_index": None,
                    }
                )

    if citations:
        logger.info(
            f"Citações extraídas do turn atual: {len(citations)} documentos únicos"
        )

    return citations


def _get_agent_response(conversation):
    """
    Extrai a resposta completa do agente especializado.
    Prioriza agentes especializados, mas retorna Agent_Orquestrador se não houver outro agente.

    As citações são extraídas dos resultados de busca (function_result) presentes
    na conversa e associadas à resposta do agente.

    Returns:
        Dict com role, author_name, text e annotations, ou None se não encontrar
    """
    if not conversation:
        logger.warning("Conversa vazia recebida")
        return None

    # Extrai citações dos resultados de busca na conversa inteira
    citations = _extract_citations_from_conversation(conversation)

    logger.debug(f"Total de mensagens na conversa: {len(conversation)}")

    # Primeiro, tenta encontrar resposta de agente especializado (não Agent_Orquestrador)
    specialized_agent_response = None

    for msg in reversed(conversation):
        role = str(getattr(msg, "role", ""))
        author_name = getattr(msg, "author_name", None)
        text = getattr(msg, "text", "")

        # Ignora mensagens de tool e user
        if role in ("tool", "user"):
            continue

        # Ignora mensagens vazias ou que parecem ser JSON de query
        if not text or text.strip().startswith("{"):
            continue

        # Ignora mensagens de terminação do Agent_Orquestrador
        if author_name == "Agent_Orquestrador" and (
            "terminated" in text.lower() or "terminate" in text.lower()
        ):
            continue

        # Se não é Agent_Orquestrador, é um agente especializado ou geral
        if author_name != "Agent_Orquestrador":
            logger.info(
                f"Resposta do agente: {author_name}, citações: {len(citations)}"
            )
            return {
                "role": role,
                "author_name": author_name,
                "text": text,
                "annotations": citations,
            }

        # Se é Agent_Orquestrador e ainda não encontrou agente especializado, guarda como fallback
        if author_name == "Agent_Orquestrador" and specialized_agent_response is None:
            specialized_agent_response = {
                "role": role,
                "author_name": author_name,
                "text": text,
                "annotations": citations,
            }

    if specialized_agent_response:
        return specialized_agent_response

    logger.warning("Nenhuma resposta útil encontrada na conversa")
    return None


@router.post(
    "/run",
    summary="Executar workflow (sem streaming)",
    description="""
    Executa o workflow de orquestração de agentes com uma mensagem do usuário.
    Retorna a resposta completa após o processamento.

    O Agent_Orquestrador analisa a mensagem e roteia para o agente especializado apropriado.
    Os agentes SSMA, ESG, Jurídico e GMO consultam a base de conhecimento corporativa (RAG) antes de responder.

    **Conversas Multi-turn**: Use o `thread_id` retornado para continuar conversas e manter contexto.

    **Primeira mensagem**: Não forneça `thread_id` para criar uma nova conversa.

    **Mensagens subsequentes**: Use o `thread_id` da resposta anterior para manter o histórico.
    """,
    response_model=WorkflowResponse,
    response_description="Resposta completa do workflow",
)
async def run_workflow(
    request: WorkflowRequest,
    auth: dict = require_auth(),
):
    """
    Executa o workflow e retorna a resposta completa.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente thread_id
        auth: Informações de autenticação (injetado automaticamente)

    Returns:
        WorkflowResponse com role, author_name, text e thread_id
    """
    try:
        logger.info(
            f"Recebida requisição de {auth.get('user_name', 'unknown')} "
            f"(método: {auth.get('auth_method', 'unknown')}): "
            f"message='{request.message[:50]}...', thread_id={request.thread_id}"
        )

        conversation, thread_id, usage_dict = await groupchat_service.run_workflow(
            request.message,
            thread_id=request.thread_id,
        )

        logger.info(
            f"Workflow executado. Conversa retornada com {len(conversation)} mensagens. "
            f"Usage: {usage_dict}"
        )

        # Build usage info from collected token data
        usage_info = None
        if usage_dict:
            input_tokens = int(usage_dict.get("input_token_count", 0) or 0)
            output_tokens = int(usage_dict.get("output_token_count", 0) or 0)
            total_tokens = int(usage_dict.get("total_token_count", 0) or 0)

            # Se total_token_count não veio, calcula
            if total_tokens == 0 and (input_tokens > 0 or output_tokens > 0):
                total_tokens = input_tokens + output_tokens

            logger.info(
                f"Usage dict recebido: {usage_dict} -> "
                f"prompt={input_tokens}, completion={output_tokens}, total={total_tokens}"
            )

            if input_tokens > 0 or output_tokens > 0:
                usage_info = UsageInfo(
                    prompt_tokens=input_tokens,
                    completion_tokens=output_tokens,
                    total_tokens=total_tokens,
                )

        # Extrai a resposta completa do agente especializado
        agent_response = _get_agent_response(conversation)

        if not agent_response:
            # Log detalhado para debug
            logger.error(
                f"Não foi possível obter resposta do agente. "
                f"Conversa tem {len(conversation)} mensagens. "
                f"Thread ID: {thread_id}"
            )

            # Se a conversa está completamente vazia, pode ser um problema no workflow
            if not conversation:
                logger.error(
                    "Workflow retornou conversa vazia - possível problema na execução"
                )
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=(
                        "O workflow não retornou nenhuma mensagem. "
                        "Verifique os logs do servidor para mais detalhes. "
                        "Possíveis causas: erro na execução do agente ou timeout."
                    ),
                )

            # Tenta retornar a última mensagem da conversa como fallback
            last_msg = conversation[-1]
            logger.warning(
                f"Usando última mensagem como fallback: "
                f"role={getattr(last_msg, 'role', 'unknown')}, "
                f"author={getattr(last_msg, 'author_name', None)}, "
                f"text_preview={str(getattr(last_msg, 'text', ''))[:100]}"
            )

            # Retorna a última mensagem mesmo que seja do Agent_Orquestrador ou tool
            fallback_citations = _extract_citations_from_conversation(conversation)
            return WorkflowResponse(
                role=str(getattr(last_msg, "role", "assistant")),
                author_name=getattr(last_msg, "author_name", None),
                text=getattr(
                    last_msg, "text", "Não foi possível obter resposta do agente."
                ),
                thread_id=thread_id,
                usage=usage_info,
                annotations=(
                    [AnnotationInfo(**a) for a in fallback_citations]
                    if fallback_citations
                    else None
                ),
            )

        # Build annotation list from agent response
        raw_annotations = agent_response.get("annotations", [])
        annotation_list = (
            [AnnotationInfo(**a) for a in raw_annotations] if raw_annotations else None
        )

        return WorkflowResponse(
            role=agent_response["role"],
            author_name=agent_response["author_name"],
            text=agent_response["text"],
            thread_id=thread_id,
            usage=usage_info,
            annotations=annotation_list,
        )

    except ServiceResponseException as e:
        logger.error(f"Erro do serviço Azure OpenAI: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Erro ao comunicar com o serviço de IA: {str(e)}",
        ) from e
    except Exception as e:  # pylint: disable=broad-exception-caught
        logger.error(f"Erro inesperado ao executar workflow: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno ao executar workflow: {str(e)}",
        ) from e
