"""
Rotas de orquestração de workflows
"""

import logging

from agent_framework.exceptions import ServiceResponseException
from fastapi import APIRouter, HTTPException, status

from src.schemas.schemas import WorkflowRequest, WorkflowResponse
from src.services.workflow_service import workflow_service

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


