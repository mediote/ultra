"""
Módulo de autenticação e autorização para a API
Suporta autenticação via Entra ID (JWT) e API Key para serviços
"""

import logging
import time
from typing import Optional

import httpx
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

logger = logging.getLogger(__name__)

# Security schemes
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthConfig:
    """Configuração de autenticação"""

    def __init__(self):
        from src.core.settings import Settings

        settings = Settings()

        # Configurações de autenticação
        self.auth_enabled: bool = settings.auth_enabled
        self.api_key: Optional[str] = settings.api_key

        # Configurações Entra ID
        self.entra_tenant_id: Optional[str] = settings.entra_tenant_id
        self.entra_client_id: Optional[str] = settings.entra_client_id
        self.entra_audience: Optional[str] = settings.entra_audience
        self.jwks_url: Optional[str] = (
            f"https://login.microsoftonline.com/{self.entra_tenant_id}/discovery/v2.0/keys"
            if self.entra_tenant_id
            else None
        )

        logger.info(
            f"Autenticação: {'HABILITADA' if self.auth_enabled else 'DESABILITADA'} "
            f"(API_KEY: {'configurada' if self.api_key else 'não configurada'})"
        )


def get_auth_config() -> AuthConfig:
    """
    Obtém a configuração de autenticação.
    Recarrega a configuração a cada chamada para garantir que mudanças no .env sejam refletidas.
    """
    # Sempre recria para garantir que mudanças no .env sejam refletidas
    # Em produção, considere usar cache com invalidação baseada em tempo
    return AuthConfig()


async def verify_api_key(
    api_key: Optional[str] = Security(api_key_header),
) -> Optional[str]:
    """Verifica API Key para autenticação de serviços"""
    config = get_auth_config()
    if config.auth_enabled is False:
        return "bypass"
    if api_key and config.api_key and api_key == config.api_key:
        return "api_key"
    return None


async def get_jwks(jwks_url: str) -> dict:
    """
    Obtém as chaves JWKS do Entra ID

    Returns:
        Dict com as chaves JWKS
    """
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(jwks_url, timeout=5.0)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"Erro ao obter JWKS: {e}")
        raise


async def verify_jwt_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> Optional[dict]:
    """Verifica JWT token do Entra ID usando JWKS"""
    config = get_auth_config()

    if config.auth_enabled is False:
        return {"sub": "dev-user", "name": "Development User"}

    if not credentials or not config.jwks_url:
        return None

    token = credentials.credentials

    try:
        # Obtém header e payload do token
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        if not kid:
            return None

        # Obtém JWKS e encontra a chave
        jwks = await get_jwks(config.jwks_url)
        key = next((jwk for jwk in jwks.get("keys", []) if jwk.get("kid") == kid), None)
        if not key:
            return None

        # Decodifica payload (validação básica - TODO: implementar verificação de assinatura)
        unverified_payload = jwt.get_unverified_claims(token)

        # Valida audience e expiração
        if (
            config.entra_audience
            and unverified_payload.get("aud") != config.entra_audience
        ):
            return None
        if unverified_payload.get("exp", 0) < time.time():
            return None

        return unverified_payload

    except (JWTError, Exception) as e:
        logger.warning(f"Erro ao validar JWT: {e}")
        return None


async def verify_auth(
    api_key: Optional[str] = Security(api_key_header),
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> dict:
    """
    Verifica autenticação via API Key ou JWT Bearer Token

    Prioridade: API Key > JWT Token
    """
    config = get_auth_config()

    # Bypass se autenticação desabilitada
    if config.auth_enabled is False:
        return {
            "auth_method": "bypass",
            "user_id": "dev-user",
            "user_name": "Development User",
        }

    # Tenta API Key primeiro
    if api_key:
        if config.api_key and api_key == config.api_key:
            return {
                "auth_method": "api_key",
                "user_id": "service",
                "user_name": "Service Account",
            }
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key inválida.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Tenta JWT Token
    if credentials:
        token_payload = await verify_jwt_token(credentials)
        if token_payload:
            return {
                "auth_method": "jwt",
                "user_id": token_payload.get("sub", "unknown"),
                "user_name": token_payload.get(
                    "name", token_payload.get("preferred_username", "User")
                ),
                "payload": token_payload,
            }

    # Nenhuma credencial válida fornecida
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autenticação necessária. Forneça X-API-Key header ou Bearer token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


# Dependency para usar nas rotas
def require_auth() -> dict:
    """
    Dependency que requer autenticação

    Usage:
        @router.post("/endpoint")
        async def my_endpoint(auth: dict = Depends(require_auth)):
            user_id = auth["user_id"]
            ...
    """
    return Depends(verify_auth)
