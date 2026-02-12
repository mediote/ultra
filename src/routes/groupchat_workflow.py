"""
Rotas de orquestração de workflows.

Este módulo define os endpoints para execução de workflows de agentes,
incluindo execução síncrona e streaming via Server-Sent Events (SSE).
"""

import json
import logging
from typing import Optional

from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from src.core.auth import require_auth
from src.schemas.schemas import (
    AnnotationInfo,
    UsageInfo,
    WorkflowRequest,
    WorkflowResponse,
)
from src.maf.workflows.group_chat.groupchat_service import (
    groupchat_workflow,
    groupchat_workflow_stream,
)

logger = logging.getLogger(__name__)

# Constantes
SNIPPET_MAX_LENGTH = 200
MESSAGE_PREVIEW_LENGTH = 50
SSE_MEDIA_TYPE = "text/event-stream"
ORCHESTRATOR_NAME = "Agent_Orquestrador"

# Mensagens de erro padronizadas
ERROR_EMPTY_CONVERSATION = (
    "O workflow não retornou nenhuma mensagem. "
    "Verifique os logs do servidor para mais detalhes. "
    "Possíveis causas: erro na execução do agente ou timeout."
)
ERROR_NEXT_SPEAKER = (
    "Erro na execução do workflow: o supervisor não retornou "
    "NEXT_SPEAKER corretamente. Verifique os logs do servidor."
)
ERROR_SERVICE_UNAVAILABLE = "Erro ao comunicar com o serviço de IA: {error}"

# Router FastAPI
router = APIRouter(prefix="/workflow", tags=["workflow"])


def _build_usage_info(usage_dict: Optional[dict]) -> Optional[UsageInfo]:
    """
    Constrói objeto UsageInfo a partir do dicionário de uso retornado pelo workflow.

    Args:
        usage_dict: Dicionário com informações de uso de tokens.

    Returns:
        Objeto UsageInfo ou None se não houver dados de uso válidos.
    """
    if not usage_dict:
        return None

    input_tokens = int(usage_dict.get("input_token_count", 0) or 0)
    output_tokens = int(usage_dict.get("output_token_count", 0) or 0)
    total_tokens = int(usage_dict.get("total_token_count", 0) or 0)

    # Se total_token_count não veio, calcula
    if total_tokens == 0 and (input_tokens > 0 or output_tokens > 0):
        total_tokens = input_tokens + output_tokens

    logger.info(
        f"Usage dict recebido: {usage_dict} -> "
        f"prompt={input_tokens}, completion={output_tokens}, "
        f"total={total_tokens}"
    )

    if input_tokens > 0 or output_tokens > 0:
        return UsageInfo(
            prompt_tokens=input_tokens,
            completion_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    return None


def _build_annotation_list(citations: list[dict]) -> Optional[list[AnnotationInfo]]:
    """
    Constrói lista de AnnotationInfo a partir de citações.

    Args:
        citations: Lista de dicionários com informações de citações.

    Returns:
        Lista de AnnotationInfo ou None se não houver citações.
    """
    if not citations:
        return None
    return [AnnotationInfo(**citation) for citation in citations]


def _handle_workflow_error(error: Exception) -> HTTPException:
    """
    Trata erros do workflow e retorna HTTPException apropriado.

    Args:
        error: Exceção capturada durante a execução do workflow.

    Returns:
        HTTPException com status code e mensagem apropriados.
    """
    error_msg = str(error)

    # Erro específico do serviço Azure OpenAI
    if isinstance(error, ServiceResponseException):
        logger.error(f"Erro do serviço Azure OpenAI: {error_msg}")
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=ERROR_SERVICE_UNAVAILABLE.format(error=error_msg),
        )

    # Erro de validação NEXT_SPEAKER
    if isinstance(error, ValueError) and "next_speaker" in error_msg.lower():
        logger.error(
            f"Erro de validação NEXT_SPEAKER: {error_msg}. "
            f"O supervisor ({ORCHESTRATOR_NAME}) deve sempre retornar "
            "NEXT_SPEAKER: [agente] ou NEXT_SPEAKER: TERMINATE"
        )
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=ERROR_NEXT_SPEAKER,
        )

    # Erro genérico
    logger.error(f"Erro inesperado ao executar workflow: {error_msg}", exc_info=True)
    user_message = "Erro interno ao executar workflow."
    if "next_speaker" in error_msg.lower():
        user_message = ERROR_NEXT_SPEAKER.replace("Verifique os logs do servidor.", "Tente novamente.")

    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"{user_message}: {error_msg}",
    )


def _build_citations_from_search_results(
    search_results: list[dict],
) -> list[dict]:
    """
    Constrói citações a partir dos resultados de busca coletados pela search tool.

    Os resultados são coletados diretamente da tool de busca via ContextVar
    durante a execução do workflow, garantindo que sempre temos acesso
    aos resultados independente da versão do agent_framework.

    Args:
        search_results: Lista de dicionários com resultados de busca contendo
            'title' e 'content'.

    Returns:
        Lista de dicionários com informações das citações (deduplicado por título).
        Cada citação contém: type, title, url, file_id, snippet, start_index, end_index.
    """
    citations = []
    seen_titles = set()

    for item in search_results:
        if not isinstance(item, dict):
            continue

        title = (item.get("title") or "").strip()
        content_text = (item.get("content") or "").strip()

        if not title or title in seen_titles:
            continue

        seen_titles.add(title)

        # Cria um snippet do conteúdo (primeiros N caracteres)
        snippet = (
            content_text[:SNIPPET_MAX_LENGTH] + "..."
            if len(content_text) > SNIPPET_MAX_LENGTH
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

    logger.info(
        f"[CITATIONS] {len(citations)} citações únicas de "
        f"{len(search_results)} resultados de busca"
    )

    return citations


def _get_agent_response(
    conversation: list,
    citations: Optional[list[dict]] = None,
) -> Optional[dict]:
    """
    Extrai a resposta completa do agente especializado da conversa.

    Prioriza respostas de agentes especializados sobre o Agent_Orquestrador.
    Retorna o Agent_Orquestrador apenas como fallback se não houver outro agente.

    Args:
        conversation: Lista de mensagens do workflow.
        citations: Lista de citações já extraídas dos search results.

    Returns:
        Dicionário com 'role', 'author_name', 'text' e 'annotations',
        ou None se não encontrar resposta válida.
    """
    if not conversation:
        logger.warning("Conversa vazia recebida")
        return None

    citations = citations or []
    logger.debug(f"Total de mensagens na conversa: {len(conversation)}")

    # Primeiro, tenta encontrar resposta de agente especializado
    # (não Agent_Orquestrador)
    specialized_agent_response: Optional[dict] = None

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
        if author_name == ORCHESTRATOR_NAME and (
            "terminated" in text.lower() or "terminate" in text.lower()
        ):
            continue

        # Se não é Agent_Orquestrador, é um agente especializado ou geral
        if author_name != ORCHESTRATOR_NAME:
            logger.info(
                f"Resposta do agente: {author_name}, citações: {len(citations)}"
            )
            return {
                "role": role,
                "author_name": author_name,
                "text": text,
                "annotations": citations,
            }

        # Se é Agent_Orquestrador e ainda não encontrou agente especializado,
        # guarda como fallback
        if author_name == ORCHESTRATOR_NAME and specialized_agent_response is None:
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
        # Usa user_id como thread_id se não fornecido
        # Isso garante que cada usuário tenha sua própria conversa isolada
        user_id = auth.get("user_id", "unknown")
        thread_id = request.thread_id or f"user_{user_id}"
        
        logger.info(
            f"Recebida requisição de {auth.get('user_name', 'unknown')} "
            f"(user_id: {user_id}, método: {auth.get('auth_method', 'unknown')}): "
            f"message='{request.message[:MESSAGE_PREVIEW_LENGTH]}...', "
            f"thread_id={thread_id}"
        )

        conversation, thread_id, usage_dict, search_results = (
            await groupchat_workflow.run_workflow(
                request.message,
                thread_id=thread_id,
            )
        )

        logger.info(
            f"Workflow executado. Conversa retornada com "
            f"{len(conversation)} mensagens. "
            f"Usage: {usage_dict}, Search results: {len(search_results)}"
        )

        # Constrói citações a partir dos resultados de busca coletados
        citations = _build_citations_from_search_results(search_results)

        # Constrói informações de uso de tokens
        usage_info = _build_usage_info(usage_dict)

        # Extrai a resposta completa do agente especializado
        agent_response = _get_agent_response(conversation, citations=citations)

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
                    detail=ERROR_EMPTY_CONVERSATION,
                )

            # Tenta retornar a última mensagem da conversa como fallback
            last_msg = conversation[-1]
            logger.warning(
                f"Usando última mensagem como fallback: "
                f"role={getattr(last_msg, 'role', 'unknown')}, "
                f"author={getattr(last_msg, 'author_name', None)}, "
                f"text_preview={str(getattr(last_msg, 'text', ''))[:MESSAGE_PREVIEW_LENGTH * 2]}"
            )

            # Retorna a última mensagem mesmo que seja do Agent_Orquestrador ou tool
            return WorkflowResponse(
                role=str(getattr(last_msg, "role", "assistant")),
                author_name=getattr(last_msg, "author_name", None),
                text=getattr(
                    last_msg, "text", "Não foi possível obter resposta do agente."
                ),
                thread_id=thread_id,
                usage=usage_info,
                annotations=_build_annotation_list(citations),
            )

        # Constrói lista de anotações a partir da resposta do agente
        raw_annotations = agent_response.get("annotations", [])
        annotation_list = _build_annotation_list(raw_annotations) if raw_annotations else None

        return WorkflowResponse(
            role=agent_response["role"],
            author_name=agent_response["author_name"],
            text=agent_response["text"],
            thread_id=thread_id,
            usage=usage_info,
            annotations=annotation_list,
        )

    except (ServiceResponseException, ValueError, Exception) as e:  # pylint: disable=broad-exception-caught
        raise _handle_workflow_error(e) from e


@router.post(
    "/run/stream",
    summary="Executar workflow com streaming SSE",
    description="""
    Executa o workflow de orquestração de agentes com streaming via Server-Sent Events (SSE).
    O texto da resposta é enviado em tempo real conforme é gerado pelos agentes.

    **Eventos SSE retornados:**
    - `thread_id` — ID da thread para continuar a conversa
    - `author` — Nome do agente especializado que está respondendo
    - `chunk` — Chunk de texto da resposta (recebido múltiplas vezes)
    - `annotations` — Citações/referências dos documentos consultados
    - `usage` — Informações de uso de tokens
    - `done` — Indica que o streaming foi concluído
    - `error` — Indica um erro durante a execução

    **Formato dos eventos:**
    ```
    event: chunk
    data: {"text": "trecho da resposta..."}
    ```

    **Conversas Multi-turn**: Use o `thread_id` do evento `thread_id` para continuar conversas.
    """,
)
async def run_workflow_stream(
    request: WorkflowRequest,
    auth: dict = require_auth(),
):
    """
    Executa o workflow com streaming SSE em tempo real.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente thread_id
        auth: Informações de autenticação (injetado automaticamente)

    Returns:
        StreamingResponse com eventos SSE
    """
    # Usa user_id como thread_id se não fornecido
    # Isso garante que cada usuário tenha sua própria conversa isolada
    user_id = auth.get("user_id", "unknown")
    thread_id = request.thread_id or f"user_{user_id}"
    
    logger.info(
        f"Recebida requisição de streaming de "
        f"{auth.get('user_name', 'unknown')} "
        f"(user_id: {user_id}, método: {auth.get('auth_method', 'unknown')}): "
        f"message='{request.message[:MESSAGE_PREVIEW_LENGTH]}...', "
        f"thread_id={thread_id}"
    )

    async def event_generator():
        """
        Gera eventos SSE para streaming da resposta do workflow.

        Yields:
            Strings formatadas como eventos SSE (event: <type>\ndata: <json>\n\n).
        """
        try:
            async for event in groupchat_workflow_stream.stream_workflow(
                request.message,
                thread_id=thread_id,
            ):
                event_type = event.get("event", "")
                event_data = event.get("data", {})
                data_json = json.dumps(event_data, ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data_json}\n\n"
        except ServiceResponseException as e:
            logger.error(f"Erro do serviço Azure OpenAI no streaming: {e}")
            error_data = json.dumps(
                {"message": ERROR_SERVICE_UNAVAILABLE.format(error=str(e))},
                ensure_ascii=False,
            )
            yield f"event: error\ndata: {error_data}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as e:  # pylint: disable=broad-exception-caught
            logger.error(
                f"Erro inesperado no streaming: {str(e)}", exc_info=True
            )
            error_data = json.dumps(
                {"message": str(e)}, ensure_ascii=False
            )
            yield f"event: error\ndata: {error_data}\n\n"
            yield "event: done\ndata: {}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type=SSE_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
