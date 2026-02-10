"""
Rotas de orquestração de workflows
"""

import json
import logging

from agent_framework import AgentRunUpdateEvent, WorkflowOutputEvent
from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from src.schemas.schemas import WorkflowInfo, WorkflowRequest, WorkflowResponse
from src.services.workflow_service import workflow_service
from src.utils.retry import is_rate_limit_error

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflow", tags=["workflow"])


def _get_last_useful_message(conversation):
    """
    Retorna a última mensagem útil da conversa, ignorando mensagens de término.
    
    Ignora:
    - Mensagens do Supervisor que são apenas de término
    - Mensagens que contêm "terminated" ou "TERMINATE" como conteúdo principal
    """
    if not conversation:
        return None
    
    # Percorre de trás para frente procurando a última mensagem útil
    for msg in reversed(conversation):
        author_name = getattr(msg, "author_name", None)
        text = getattr(msg, "text", str(msg)).strip()
        role = getattr(msg, "role", None)
        
        # Ignora mensagens de término do supervisor
        if author_name == "Supervisor":
            # Se contém apenas TERMINATE ou mensagem de término, ignora
            if "TERMINATE" in text.upper() or "terminated" in text.lower():
                continue
        
        # Ignora mensagens vazias ou apenas com NEXT_SPEAKER
        if not text or text.upper().strip() == "NEXT_SPEAKER: TERMINATE":
            continue
        
        # Retorna a primeira mensagem útil encontrada (última na ordem original)
        return msg
    
    # Se não encontrou nenhuma mensagem útil, retorna a última
    return conversation[-1] if conversation else None


@router.post(
    "/run",
    response_model=WorkflowResponse,
    summary="Executar workflow",
    description="""
    Executa o workflow de orquestração de agentes com uma mensagem do usuário.

    O supervisor analisa a mensagem e roteia para o agente especializado apropriado.
    Os agentes SSMA, ESG, Jurídico e GMO consultam a base de conhecimento corporativa (RAG) antes de responder.

    **Conversas Multi-turn**: Use o `thread_id` retornado para continuar conversas e manter contexto.

    **Primeira mensagem**: Não forneça `thread_id` para criar uma nova conversa.

    **Mensagens subsequentes**: Use o `thread_id` da resposta anterior para manter o histórico.
    """,
    response_description=(
        "Resposta contendo a última mensagem da conversa, status e thread_id "
        "para continuidade"
    ),
    responses={
        200: {
            "description": "Workflow executado com sucesso",
            "content": {
                "application/json": {
                    "example": {
                        "conversation": [
                            {
                                "role": "user",
                                "author_name": "João Silva",
                                "text": "Quais EPIs são obrigatórios?",
                            },
                            {
                                "role": "assistant",
                                "author_name": "Agente_SSMA",
                                "text": "De acordo com o Procedimento...",
                            },
                        ],
                        "status": "completed",
                        "thread_id": "thread-12345",
                    }
                }
            },
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {
                "application/json": {"example": {"detail": "Erro ao executar workflow"}}
            },
        },
    },
)
async def run_workflow(request: WorkflowRequest):
    """
    Executa o workflow com a mensagem do usuário.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente
                 thread_id e author_name

    Returns:
        WorkflowResponse com a última mensagem da conversa, status e thread_id
    """
    try:
        conversation, thread_id = await workflow_service.run_workflow(
            request.message,
            author_name=request.author_name,
            thread_id=request.thread_id,
        )

        # Retorna apenas a última mensagem útil da conversa
        last_message = _get_last_useful_message(conversation)
        if last_message:
            last_message_dict = {
                "role": str(last_message.role),
                "author_name": getattr(last_message, "author_name", None),
                "text": getattr(last_message, "text", str(last_message)),
            }
            conversation_dict = [last_message_dict]
        else:
            conversation_dict = []

        return WorkflowResponse(
            conversation=conversation_dict, status="completed", thread_id=thread_id
        )
    except ServiceResponseException as e:
        if is_rate_limit_error(e):
            logger.error(f"Rate limit error após retries: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Serviço temporariamente indisponível devido a limite de "
                    "taxa. Tente novamente em alguns instantes."
                ),
            ) from e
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


@router.post(
    "/run/stream",
    summary="Executar workflow com streaming",
    description="""
    Executa o workflow com streaming de eventos em tempo real via Server-Sent Events (SSE).

    **Uso**: Ideal para interfaces que precisam mostrar atualizações em tempo
             real enquanto os agentes processam a resposta.

    **Formato de eventos**:
    - `agent_update`: Atualizações durante a execução do agente
    - `workflow_complete`: Evento final com a última mensagem da conversa
    - `error`: Erro durante a execução

    **Exemplo de eventos**:
    ```
    data: {"type": "agent_update", "executor_id": "Agente_SSMA",
           "text": "Buscando informações..."}

    data: {"type": "workflow_complete", "conversation": [{"role": "assistant", ...}]}
    ```

    **Conversas Multi-turn**: Use `thread_id` para manter contexto, assim como no endpoint `/run`.
    """,
    response_description=(
        "Stream de eventos Server-Sent Events (SSE) com atualizações "
        "em tempo real"
    ),
    responses={
        200: {
            "description": "Stream de eventos iniciado com sucesso",
            "content": {
                "text/event-stream": {
                    "example": (
                        'data: {"type": "agent_update", "executor_id": '
                        '"Agente_SSMA", "text": "Buscando informações..."}\n\n'
                        'data: {"type": "workflow_complete", '
                        '"conversation": [...]}\n\n'
                    ),
                }
            },
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {
                "text/event-stream": {
                    "example": (
                        'data: {"type": "error", "message": '
                        '"Erro ao executar workflow"}\n\n'
                    ),
                }
            },
        },
    },
)
async def run_workflow_stream(request: WorkflowRequest):
    """
    Executa o workflow com streaming de eventos em tempo real.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente
                 thread_id e author_name

    Returns:
        StreamingResponse com eventos SSE contendo atualizações em tempo real
    """

    async def generate():
        try:
            async for event in workflow_service.run_workflow_stream(
                request.message,
                author_name=request.author_name,
                thread_id=request.thread_id,
            ):
                if isinstance(event, AgentRunUpdateEvent):
                    # Formata evento de atualização do agente
                    eid = getattr(
                        event,
                        "executor_id",
                        getattr(event, "agent_id", "Unknown"),
                    )
                    response = getattr(event, "response", None)
                    text = ""
                    if response:
                        text = getattr(response, "text", str(response))

                    event_data = {
                        "type": "agent_update",
                        "executor_id": eid,
                        "text": text,
                    }
                    yield f"data: {json.dumps(event_data)}\n\n"

                elif isinstance(event, WorkflowOutputEvent):
                    # Formata evento de conclusão do workflow
                    # Retorna apenas a última mensagem útil
                    conversation = event.data
                    last_message = _get_last_useful_message(conversation)
                    if last_message:
                        last_message_dict = {
                            "role": (
                                str(last_message.role)
                                if hasattr(last_message, "role")
                                else "unknown"
                            ),
                            "author_name": getattr(
                                last_message, "author_name", None
                            ),
                            "text": getattr(last_message, "text", str(last_message)),
                        }
                        conversation_dict = [last_message_dict]
                    else:
                        conversation_dict = []

                    event_data = {
                        "type": "workflow_complete",
                        "conversation": conversation_dict,
                    }
                    yield f"data: {json.dumps(event_data)}\n\n"
        except ServiceResponseException as e:
            if is_rate_limit_error(e):
                logger.error(f"Rate limit error após retries: {str(e)}")
                error_data = {
                    "type": "error",
                    "message": (
                        "Serviço temporariamente indisponível devido a limite de "
                        "taxa. Tente novamente em alguns instantes."
                    ),
                    "error_code": 429,
                }
            else:
                logger.error(f"Erro do serviço Azure OpenAI: {str(e)}")
                error_data = {
                    "type": "error",
                    "message": f"Erro ao comunicar com o serviço de IA: {str(e)}",
                    "error_code": 503,
                }
            yield f"data: {json.dumps(error_data)}\n\n"
        except Exception as e:  # pylint: disable=broad-exception-caught
            logger.error(f"Erro inesperado ao executar workflow: {str(e)}")
            error_data = {
                "type": "error",
                "message": f"Erro interno ao executar workflow: {str(e)}",
                "error_code": 500,
            }
            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.get(
    "/info",
    response_model=WorkflowInfo,
    summary="Informações do workflow",
    description="""
    Retorna informações detalhadas sobre o workflow de orquestração.

    Inclui:
    - Nome e descrição do workflow
    - Lista de todos os agentes participantes
    - Capacidades e funções de cada agente
    """,
    response_description=(
        "Informações completas sobre o workflow e agentes"
    ),
    responses={
        200: {
            "description": "Informações do workflow retornadas com sucesso",
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {
                "application/json": {
                    "example": {"detail": "Erro ao obter informações do workflow"}
                }
            },
        },
    },
)
async def get_workflow_info():
    """
    Retorna informações sobre o workflow de orquestração.

    Returns:
        WorkflowInfo com nome, descrição e lista de agentes participantes
    """
    try:
        info = workflow_service.get_workflow_info()
        return WorkflowInfo(**info)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
