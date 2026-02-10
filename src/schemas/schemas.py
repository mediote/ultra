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
    stream: bool = Field(
        default=False,
        description=(
            "Se deve retornar streaming de eventos. Use true para respostas "
            "em tempo real via Server-Sent Events."
        ),
        example=False,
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
                "stream": False,
            }
        }
    }


class WorkflowResponse(BaseModel):
    """Schema para resposta de execução de workflow"""

    conversation: List[dict] = Field(
        ...,
        description=(
            "Lista de mensagens da conversa, incluindo mensagens do usuário "
            "e respostas dos agentes"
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
                        "role": "user",
                        "author_name": "João Silva",
                        "text": (
                            "Quais EPIs são obrigatórios para atividades em "
                            "espaço confinado?"
                        ),
                    },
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


class AgentMessage(BaseModel):
    """Schema para mensagem de agente"""

    role: str = Field(
        ...,
        description="Role da mensagem (user, assistant, system, etc)",
        example="assistant",
    )
    author_name: Optional[str] = Field(
        None,
        description=(
            "Nome do autor da mensagem (nome do agente ou usuário)"
        ),
        example="Agente_SSMA",
    )
    text: str = Field(
        ...,
        description="Texto da mensagem",
        example="De acordo com o Procedimento de Espaço Confinado...",
    )


class HealthResponse(BaseModel):
    """Schema para resposta de health check"""

    status: str = Field(
        default="healthy",
        description="Status do serviço. Valores possíveis: 'healthy', 'unhealthy'",
        example="healthy",
    )
    version: str = Field(
        default="1.0.0", description="Versão da API", example="1.0.0"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "healthy",
                "version": "1.0.0",
            }
        }
    }


class AgentInfo(BaseModel):
    """Schema para informações de um agente"""

    name: str = Field(
        ...,
        description="Nome do agente (identificador único)",
        example="Agente_SSMA",
    )
    description: str = Field(
        default="",
        description="Descrição das capacidades e função do agente",
        example=(
            "Agente especializado em Segurança, Saúde e Meio Ambiente. "
            "Consulta base de conhecimento corporativa via RAG."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "Agente_SSMA",
                "description": (
                    "Agente especializado em Segurança, Saúde e Meio Ambiente"
                ),
            }
        }
    }


class WorkflowInfo(BaseModel):
    """Schema para informações de um workflow"""

    name: str = Field(
        ..., description="Nome do workflow", example="Ultragaz Workflow"
    )
    description: str = Field(
        ...,
        description="Descrição do workflow e sua função",
        example=(
            "Workflow de orquestração de agentes especializados Ultragaz"
        ),
    )
    agents: List[str] = Field(
        ...,
        description="Lista de nomes dos agentes participantes no workflow",
        example=[
            "Supervisor",
            "Agente_SSMA",
            "Agente_ESG",
            "Agente_Juridico",
            "Agente_SNOW",
        ],
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "Ultragaz Workflow",
                "description": "Workflow de orquestração de agentes especializados",
                "agents": [
                    "Supervisor",
                    "Agente_SSMA",
                    "Agente_ESG",
                    "Agente_Juridico",
                    "Agente_SNOW",
                ],
            }
        }
    }
