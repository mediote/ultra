"""
Schemas Pydantic para requisições e respostas da API
"""

from typing import Optional

from pydantic import BaseModel, Field


class WorkflowRequest(BaseModel):
    """Schema para requisição de execução de workflow"""

    message: str = Field(
        ...,
        description="Mensagem do usuário para o workflow",
        example="Quais EPIs são obrigatórios para atividades em espaço confinado?",
        min_length=1,
    )
    author_name: Optional[str] = Field(
        None,
        description="Nome do autor da mensagem (opcional, para primeira mensagem)",
        example="João Silva",
    )
    thread_id: Optional[str] = Field(
        None,
        description=(
            "ID da thread para continuar conversa (opcional, cria nova thread "
            "se não fornecido). Use o thread_id retornado em respostas "
            "anteriores para manter contexto."
        ),
        example="thread-12345",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "message": (
                    "Quais EPIs são obrigatórios para atividades em "
                    "espaço confinado?"
                ),
                "author_name": "João Silva",
                "thread_id": None,
            }
        }
    }


class WorkflowResponse(BaseModel):
    """Schema para resposta de execução de workflow"""

    role: str = Field(
        ...,
        description="Role da mensagem (assistant, user, etc.)",
        example="assistant",
    )
    author_name: Optional[str] = Field(
        None,
        description="Nome do autor/agente que gerou a resposta",
        example="Agente_GMO",
    )
    text: str = Field(
        ...,
        description="Texto da resposta do agente especializado",
        example="Um agente de GMO é responsável por planejar...",
    )
    thread_id: str = Field(
        ...,
        description="ID da thread para continuar a conversa",
        example="thread-12345",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "role": "assistant",
                "author_name": "Agente_GMO",
                "text": (
                    "Um agente de GMO é responsável por planejar e coordenar "
                    "projetos de gestão de mudanças organizacionais..."
                ),
                "thread_id": "thread-12345",
            }
        }
    }
