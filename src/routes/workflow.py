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
                        chunk_data = {
                            "type": "chunk",
                            "text": text_chunk,
                        }
                        yield (
                            f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"
                        )

                # WorkflowOutputEvent: evento final com conversa completa
                elif isinstance(event, WorkflowOutputEvent):
                    conversation = event.data

                    # Converte todas as mensagens para dicionário
                    for msg in conversation:
                        conversation_dict.append({
                            "role": str(getattr(msg, "role", "unknown")),
                            "author_name": getattr(msg, "author_name", None),
                            "text": getattr(msg, "text", str(msg)),
                        })

                    # Atualiza thread no service
                    workflow_service.update_thread(thread_id_used, conversation)

                    # Envia evento final
                    complete_data = {
                        "type": "complete",
                        "conversation": conversation_dict,
                        "thread_id": thread_id,
                    }
                    yield (
                        f"data: {json.dumps(complete_data, ensure_ascii=False)}\n\n"
                    )
                    return

        except ServiceResponseException as e:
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
            "X-Accel-Buffering": "no",
        },
    )
