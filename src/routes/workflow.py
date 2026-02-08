"""
Rotas de orquestração de workflows
"""

import json
from typing import List

from agent_framework import AgentRunUpdateEvent, ChatMessage, WorkflowOutputEvent
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from src.schemas.schemas import WorkflowInfo, WorkflowRequest, WorkflowResponse
from src.services.workflow_service import workflow_service

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/run", response_model=WorkflowResponse)
async def run_workflow(request: WorkflowRequest):
    """Executa o workflow com a mensagem do usuário"""
    conversation, thread_id = await workflow_service.run_workflow(
        request.message, 
        author_name=request.author_name,
        thread_id=request.thread_id
    )

    conversation_dict = [
        {
            "role": str(msg.role),
            "author_name": getattr(msg, "author_name", None),
            "text": getattr(msg, "text", str(msg)),
        }
        for msg in conversation
    ]

    return WorkflowResponse(
        conversation=conversation_dict, 
        status="completed",
        thread_id=thread_id
    )


@router.post("/run/stream")
async def run_workflow_stream(request: WorkflowRequest):
    """
    Executa o workflow com streaming de eventos

    Args:
        request: Requisição com a mensagem do usuário

    Returns:
        Streaming de eventos do workflow
    """

    async def generate():
        try:
            async for event in workflow_service.run_workflow_stream(
                request.message, 
                author_name=request.author_name,
                thread_id=request.thread_id
            ):
                if isinstance(event, AgentRunUpdateEvent):
                    # Formata evento de atualização do agente
                    eid = getattr(
                        event, "executor_id", getattr(event, "agent_id", "Unknown")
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
                    conversation = event.data
                    conversation_dict = []
                    for msg in conversation:
                        conversation_dict.append(
                            {
                                "role": (
                                    str(msg.role) if hasattr(msg, "role") else "unknown"
                                ),
                                "author_name": getattr(msg, "author_name", None),
                                "text": getattr(msg, "text", str(msg)),
                            }
                        )

                    event_data = {
                        "type": "workflow_complete",
                        "conversation": conversation_dict,
                    }
                    yield f"data: {json.dumps(event_data)}\n\n"
        except Exception as e:
            error_data = {
                "type": "error",
                "message": str(e),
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


@router.get("/info", response_model=WorkflowInfo)
async def get_workflow_info():
    """Retorna informações sobre o workflow"""
    try:
        info = workflow_service.get_workflow_info()
        return WorkflowInfo(**info)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
