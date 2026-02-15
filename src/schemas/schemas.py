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
            "ID da thread para continuar conversa (opcional). "
            "Se não fornecido, será usado automaticamente o user_id do usuário logado. "
            "Use o thread_id retornado em respostas anteriores para manter contexto."
        ),
        example="user_abc123-def456-ghi789",
    )
    config: Optional[str] = Field(
        None,
        description=(
            "Nome do arquivo de configuracao em src/flows (opcional). "
            "Exemplo: group_chat_workflow.yaml ou ssma.yaml. "
            "Se nao informado, usa a configuracao padrao da API."
        ),
        example="group_chat_workflow.yaml",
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
                "config": "group_chat_workflow.yaml",
            }
        }
    }


class UsageInfo(BaseModel):
    """Informações de uso de tokens da resposta"""

    prompt_tokens: int = Field(
        0, description="Número de tokens no prompt (input)"
    )
    completion_tokens: int = Field(
        0, description="Número de tokens na resposta (output)"
    )
    total_tokens: int = Field(
        0, description="Total de tokens consumidos"
    )


class AnnotationInfo(BaseModel):
    """Informação de citação/referência de documento consultado pelo agente"""

    type: str = Field(
        "file_citation",
        description="Tipo da citação (file_citation, uri_citation)",
    )
    title: str = Field(
        "",
        description="Título/label do documento referenciado",
    )
    url: Optional[str] = Field(
        None,
        description="URL para citações de URI",
    )
    file_id: Optional[str] = Field(
        None,
        description="ID do arquivo para citações de arquivo",
    )
    snippet: Optional[str] = Field(
        None,
        description="Trecho citado do documento fonte",
    )
    start_index: Optional[int] = Field(
        None,
        description="Índice inicial no texto onde a citação se aplica",
    )
    end_index: Optional[int] = Field(
        None,
        description="Índice final no texto onde a citação se aplica",
    )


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
    usage: Optional[UsageInfo] = Field(
        None,
        description="Informações de uso de tokens (quando disponível)",
    )
    annotations: Optional[List[AnnotationInfo]] = Field(
        None,
        description="Citações/referências dos documentos consultados pelo agente",
    )
    html_content: Optional[str] = Field(
        None,
        description="Conteúdo HTML para renderização (ex: gráficos Plotly)",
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
                "usage": {
                    "prompt_tokens": 150,
                    "completion_tokens": 200,
                    "total_tokens": 350,
                },
                "annotations": [
                    {
                        "type": "file_citation",
                        "title": "PG-CO.72.0015 - Diretrizes PPR",
                        "snippet": "Trecho do documento...",
                        "start_index": 10,
                        "end_index": 50,
                    }
                ],
            }
        }
    }
