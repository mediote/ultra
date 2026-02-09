"""
Rotas de health check
"""

from fastapi import APIRouter

from src.schemas.schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="Health check",
    description="""
    Endpoint de health check para verificar o status da aplicação.
    
    **Uso**: Ideal para monitoramento, load balancers e verificações de disponibilidade.
    
    **Resposta**:
    - `status`: Status do serviço ('healthy' ou 'unhealthy')
    - `version`: Versão da API
    
    **Status codes**:
    - 200: Serviço está saudável
    """,
    response_description="Status do serviço e versão da API",
    responses={
        200: {
            "description": "Serviço está saudável",
            "content": {
                "application/json": {
                    "example": {"status": "healthy", "version": "1.0.0"}
                }
            },
        },
    },
)
async def health_check():
    """
    Endpoint de health check para verificar o status da aplicação.
    
    Returns:
        HealthResponse com status e versão da API
    """
    return HealthResponse(status="healthy", version="1.0.0")
