"""
Rotas de health check
"""

from fastapi import APIRouter

from src.schemas.schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_check():
    """Endpoint de health check"""
    return HealthResponse(status="healthy", version="1.0.0")
