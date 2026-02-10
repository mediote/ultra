"""
Schemas Pydantic para requisições e respostas da API
"""

from typing import List, Optional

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

    conversation: List[dict] = Field(
        ...,
        description=(
            "Lista contendo apenas a última mensagem da conversa "
            "(resposta do agente ou mensagem do usuário)"
        ),
    )
    status: str = Field(
        default="completed",
        description="Status da execução do workflow",
        example="completed",
    )
    thread_id: Optional[str] = Field(
        None,
        description=(
            "ID da thread da conversa. Use este ID em requisições "
            "subsequentes para manter o contexto da conversa."
        ),
        example="thread-12345",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "conversation": [
                    {
                        "role": "assistant",
                        "author_name": "Agente_SSMA",
                        "text": (
                            "De acordo com o Procedimento de Espaço Confinado, "
                            "são obrigatórios capacete, calçado de segurança, "
                            "luvas e proteção respiratória quando houver "
                            "risco atmosférico."
                        ),
                    },
                ],
                "status": "completed",
                "thread_id": "thread-12345",
            }
        }
    }


