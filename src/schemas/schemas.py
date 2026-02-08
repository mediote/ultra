"""
Schemas Pydantic para requisições e respostas da API
"""

from typing import List, Optional

from pydantic import BaseModel, Field


class WorkflowRequest(BaseModel):
    """Schema para requisição de execução de workflow"""

    message: str = Field(..., description="Mensagem do usuário para o workflow")
    author_name: Optional[str] = Field(
        None, description="Nome do autor da mensagem (opcional, para primeira mensagem)"
    )
    thread_id: Optional[str] = Field(
        None, description="ID da thread para continuar conversa (opcional, cria nova thread se não fornecido)"
    )
    stream: bool = Field(
        default=False, description="Se deve retornar streaming de eventos"
    )


class WorkflowResponse(BaseModel):
    """Schema para resposta de execução de workflow"""

    conversation: List[dict] = Field(..., description="Lista de mensagens da conversa")
    status: str = Field(default="completed", description="Status da execução")
    thread_id: Optional[str] = Field(None, description="ID da thread da conversa")


class AgentMessage(BaseModel):
    """Schema para mensagem de agente"""

    role: str = Field(..., description="Role da mensagem (user, assistant, etc)")
    author_name: Optional[str] = Field(None, description="Nome do autor da mensagem")
    text: str = Field(..., description="Texto da mensagem")


class HealthResponse(BaseModel):
    """Schema para resposta de health check"""

    status: str = Field(default="healthy", description="Status do serviço")
    version: str = Field(default="1.0.0", description="Versão da API")


class AgentInfo(BaseModel):
    """Schema para informações de um agente"""

    name: str = Field(..., description="Nome do agente")
    description: str = Field(..., description="Descrição do agente")


class WorkflowInfo(BaseModel):
    """Schema para informações de um workflow"""

    name: str = Field(..., description="Nome do workflow")
    description: str = Field(..., description="Descrição do workflow")
    agents: List[str] = Field(
        ..., description="Lista de nomes dos agentes participantes"
    )
