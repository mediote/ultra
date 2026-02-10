"""
Rotas de orquestração de workflows
"""

import json
import logging

from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter, HTTPException, status

from src.schemas.schemas import WorkflowRequest, WorkflowResponse
from src.services.workflow_service import workflow_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflow", tags=["workflow"])


def _get_agent_response(conversation):
    """
    Extrai a resposta completa do agente especializado.
    Ignora mensagens do supervisor, tool e user.

    Returns:
        Dict com role, author_name e text, ou None se não encontrar
    """
    if not conversation:
        logger.warning("Conversa vazia recebida")
        return None

    # Log para debug
    logger.debug(f"Total de mensagens na conversa: {len(conversation)}")
    for idx, msg in enumerate(conversation):
        role = str(getattr(msg, "role", ""))
        author_name = getattr(msg, "author_name", None)
        text = getattr(msg, "text", "")[:100] if getattr(msg, "text", "") else ""
        logger.debug(f"Mensagem {idx}: role={role}, author={author_name}, text_preview={text}")

    # Percorre a conversa de trás para frente procurando a última resposta útil
    for msg in reversed(conversation):
        role = str(getattr(msg, "role", ""))
        author_name = getattr(msg, "author_name", None)
        text = getattr(msg, "text", "")

        # Ignora mensagens do supervisor, tool e user
        if author_name == "Supervisor":
            logger.debug(f"Ignorando mensagem do Supervisor: {text[:50]}")
            continue
        if role == "tool":
            logger.debug(f"Ignorando mensagem de tool: {text[:50]}")
            continue
        if role == "user":
            logger.debug(f"Ignorando mensagem do user: {text[:50]}")
            continue

        # Ignora mensagens vazias ou que parecem ser JSON de query
        if not text:
            logger.debug("Ignorando mensagem vazia")
            continue
        if text.strip().startswith("{"):
            logger.debug(f"Ignorando mensagem que parece JSON: {text[:50]}")
            continue

        # Retorna o objeto completo da primeira mensagem útil do agente especializado
        logger.debug(f"Encontrada resposta útil: role={role}, author={author_name}")
        return {
            "role": role,
            "author_name": author_name,
            "text": text,
        }

    logger.warning("Nenhuma resposta útil encontrada na conversa")
    return None


@router.post(
    "/run",
    summary="Executar workflow (sem streaming)",
    description="""
    Executa o workflow de orquestração de agentes com uma mensagem do usuário.
    Retorna a resposta completa após o processamento.

    O supervisor analisa a mensagem e roteia para o agente especializado apropriado.
    Os agentes SSMA, ESG, Jurídico e GMO consultam a base de conhecimento corporativa (RAG) antes de responder.

    **Conversas Multi-turn**: Use o `thread_id` retornado para continuar conversas e manter contexto.

    **Primeira mensagem**: Não forneça `thread_id` para criar uma nova conversa.

    **Mensagens subsequentes**: Use o `thread_id` da resposta anterior para manter o histórico.
    """,
    response_model=WorkflowResponse,
    response_description="Resposta completa do workflow",
)
async def run_workflow(request: WorkflowRequest):
    """
    Executa o workflow e retorna a resposta completa.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente thread_id

    Returns:
        WorkflowResponse com role, author_name, text e thread_id
    """
    try:
        conversation, thread_id = await workflow_service.run_workflow(
            request.message,
            thread_id=request.thread_id,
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
            # Tenta retornar a última mensagem da conversa como fallback
            if conversation:
                last_msg = conversation[-1]
                logger.warning(
                    f"Usando última mensagem como fallback: "
                    f"role={getattr(last_msg, 'role', 'unknown')}, "
                    f"author={getattr(last_msg, 'author_name', None)}"
                )
                return WorkflowResponse(
                    role=str(getattr(last_msg, "role", "assistant")),
                    author_name=getattr(last_msg, "author_name", None),
                    text=getattr(last_msg, "text", "Não foi possível obter resposta do agente."),
                    thread_id=thread_id,
                )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Não foi possível obter resposta do agente. A conversa está vazia.",
            )

        return WorkflowResponse(
            role=agent_response["role"],
            author_name=agent_response["author_name"],
            text=agent_response["text"],
            thread_id=thread_id,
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
