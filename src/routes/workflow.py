"""
Rotas de orquestração de workflows
"""

import json
import logging

from agent_framework import AgentResponseUpdate, WorkflowOutputEvent
from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from src.schemas.schemas import WorkflowRequest
from src.services.workflow_service import workflow_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflow", tags=["workflow"])


def _get_agent_response_text(conversation):
    """
    Extrai apenas o texto da resposta final do agente especializado.
    Ignora mensagens do supervisor, tool e user.
    """
    # Percorre a conversa de trás para frente procurando a última resposta útil
    for msg in reversed(conversation):
        role = str(getattr(msg, "role", ""))
        author_name = getattr(msg, "author_name", None)
        text = getattr(msg, "text", "")

        # Ignora mensagens do supervisor, tool e user
        if author_name == "Supervisor":
            continue
        if role == "tool":
            continue
        if role == "user":
            continue

        # Ignora mensagens vazias ou que parecem ser JSON de query
        if not text or text.strip().startswith("{"):
            continue

        # Retorna o texto da primeira mensagem útil do agente especializado
        return text

    return ""


@router.post(
    "/run",
    summary="Executar workflow",
    description="""
    Executa o workflow de orquestração de agentes com uma mensagem do usuário.

    O supervisor analisa a mensagem e roteia para o agente especializado apropriado.
    Os agentes SSMA, ESG, Jurídico e GMO consultam a base de conhecimento corporativa (RAG) antes de responder.

    **Conversas Multi-turn**: Use o `thread_id` retornado para continuar conversas e manter contexto.

    **Primeira mensagem**: Não forneça `thread_id` para criar uma nova conversa.

    **Mensagens subsequentes**: Use o `thread_id` da resposta anterior para manter o histórico.

    **Streaming**: A resposta é enviada em streaming via Server-Sent Events (SSE).
    """,
    response_description="Stream de eventos SSE com atualizações em tempo real",
    responses={
        200: {
            "description": "Stream de eventos iniciado",
            "content": {"text/event-stream": {}},
        },
        500: {
            "description": "Erro interno do servidor",
            "content": {"text/event-stream": {}},
        },
    },
)
async def run_workflow(request: WorkflowRequest):
    """
    Executa o workflow com streaming de eventos em tempo real.

    Args:
        request: Requisição contendo a mensagem do usuário e opcionalmente thread_id

    Returns:
        StreamingResponse com eventos SSE contendo atualizações em tempo real
    """

    async def generate():
        """Gerador assíncrono que produz eventos SSE"""
        try:
            # Obtém workflow e mensagens preparadas
            workflow, messages, thread_id_used = (
                workflow_service.get_workflow_and_messages(
                    request.message,
                    thread_id=request.thread_id,
                )
            )

            conversation_dict = []
            thread_id = thread_id_used

            # Processa eventos do workflow em streaming
            async for event in workflow.run_stream(messages):
                # AgentResponseUpdate: chunks incrementais de texto
                if isinstance(event, AgentResponseUpdate):
                    text_chunk = event.data
                    if text_chunk:
                        # Envia apenas o texto puro, sem prefixo data:
                        yield text_chunk

                # WorkflowOutputEvent: evento final com conversa completa
                elif isinstance(event, WorkflowOutputEvent):
                    conversation = event.data

                    # Atualiza thread no service
                    workflow_service.update_thread(thread_id_used, conversation)

                    # Extrai apenas o texto da resposta do agente especializado
                    agent_text = _get_agent_response_text(conversation)

                    # Envia apenas o texto puro da resposta do agente, sem prefixo data:
                    yield agent_text
                    return

        except ServiceResponseException as e:
            logger.error(f"Erro do serviço Azure OpenAI: {str(e)}")
            error_message = f"Erro ao comunicar com o serviço de IA: {str(e)}"
            yield error_message
        except Exception as e:  # pylint: disable=broad-exception-caught
            logger.error(f"Erro inesperado ao executar workflow: {str(e)}")
            error_message = f"Erro interno ao executar workflow: {str(e)}"
            yield error_message

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
