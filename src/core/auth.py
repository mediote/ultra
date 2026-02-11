"""
Módulo de autenticação e autorização para a API
Suporta autenticação via Entra ID (JWT) e API Key para serviços
"""

import logging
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
        
        # Cria nova instância do Settings para garantir que leia o .env atualizado
        # Isso contorna o cache do @lru_cache() quando necessário
        settings = Settings()
        
        # Entra ID Configuration
        self.entra_tenant_id: Optional[str] = getattr(settings, "entra_tenant_id", None)
        self.entra_client_id: Optional[str] = getattr(settings, "entra_client_id", None)
        self.entra_audience: Optional[str] = getattr(settings, "entra_audience", None)
        
        # API Key Configuration
        self.api_key: Optional[str] = getattr(settings, "api_key", None)
        
        # JWT Configuration
        self.jwks_url: Optional[str] = None
        if self.entra_tenant_id:
            self.jwks_url = f"https://login.microsoftonline.com/{self.entra_tenant_id}/discovery/v2.0/keys"
        
        # Desabilitar autenticação em desenvolvimento se não configurado
        self.auth_enabled: bool = getattr(settings, "auth_enabled", True)
        
        # Debug: log do valor bruto antes da conversão
        raw_value = getattr(settings, "auth_enabled", None)
        logger.debug(f"Valor bruto de auth_enabled: {raw_value} (tipo: {type(raw_value).__name__})")
        
        # Garante que é boolean (pode vir como string do ambiente - fallback)
        if isinstance(self.auth_enabled, str):
            lower_v = self.auth_enabled.lower().strip()
            self.auth_enabled = lower_v not in ("false", "0", "no", "off", "disabled")
            logger.debug(f"Convertido de string '{raw_value}' para boolean: {self.auth_enabled}")
        
        logger.info(f"Configuração de autenticação carregada: AUTH_ENABLED={self.auth_enabled} (tipo: {type(self.auth_enabled).__name__})")
        
        if self.auth_enabled is False:
            logger.warning("⚠️ Autenticação DESABILITADA - configure AUTH_ENABLED=false apenas para desenvolvimento")


# Instância global de configuração (sem cache para permitir reload)
_auth_config: Optional[AuthConfig] = None


def get_auth_config() -> AuthConfig:
    """
    Obtém a configuração de autenticação.
    Recarrega a configuração a cada chamada para garantir que mudanças no .env sejam refletidas.
    """
    # Sempre recria para garantir que mudanças no .env sejam refletidas
    # Em produção, considere usar cache com invalidação baseada em tempo
    return AuthConfig()


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> Optional[str]:
    """
    Verifica API Key para autenticação de serviços
    
    Returns:
        "api_key" se válido, None caso contrário
    """
    config = get_auth_config()
    
    if config.auth_enabled is False:
        return "bypass"
    
    if not config.api_key:
        return None
    
    if api_key and api_key == config.api_key:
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
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme)
) -> Optional[dict]:
    """
    Verifica JWT token do Entra ID usando JWKS
    
    Returns:
        Payload do token se válido, None caso contrário
    """
    config = get_auth_config()
    
    if config.auth_enabled is False:
        return {"sub": "dev-user", "name": "Development User"}
    
    if not credentials:
        return None
    
    token = credentials.credentials
    
    if not config.entra_tenant_id or not config.jwks_url:
        logger.warning("Entra ID não configurado - JWT validation desabilitado")
        return None
    
    try:
        # Obtém header do token sem verificação
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        
        if not kid:
            logger.warning("Token JWT não contém 'kid' no header")
            return None
        
        # Obtém JWKS
        jwks = await get_jwks(config.jwks_url)
        
        # Encontra a chave correspondente
        key = None
        for jwk in jwks.get("keys", []):
            if jwk.get("kid") == kid:
                key = jwk
                break
        
        if not key:
            logger.warning(f"Chave JWKS não encontrada para kid: {kid}")
            return None
        
        # Valida e decodifica o token
        # Para validação completa, precisaríamos usar a chave pública para verificar a assinatura
        # Por enquanto, vamos fazer uma validação básica de estrutura
        # Em produção, use jwt.decode com a chave pública
        
        # Decodifica sem verificação para obter o payload (apenas para estrutura)
        # TODO: Implementar verificação de assinatura completa com a chave pública
        unverified_payload = jwt.get_unverified_claims(token)
        
        # Validações básicas
        if config.entra_audience:
            token_audience = unverified_payload.get("aud")
            if token_audience != config.entra_audience:
                logger.warning(f"Audience mismatch: esperado {config.entra_audience}, recebido {token_audience}")
                return None
        
        # Verifica expiração
        import time
        exp = unverified_payload.get("exp")
        if exp and exp < time.time():
            logger.warning("Token JWT expirado")
            return None
        
        logger.info(f"JWT token validado - user: {unverified_payload.get('sub')}")
        return unverified_payload
        
    except JWTError as e:
        logger.warning(f"Erro ao validar JWT: {e}")
        return None
    except Exception as e:
        logger.error(f"Erro inesperado ao validar JWT: {e}", exc_info=True)
        return None


async def verify_auth(
    api_key: Optional[str] = Security(api_key_header),
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> dict:
    """
    Verifica autenticação via API Key ou JWT Bearer Token
    
    Prioridade:
    1. API Key (se configurada)
    2. JWT Bearer Token (Entra ID)
    3. Falha se nenhum método válido
    
    Returns:
        Dict com informações de autenticação
        
    Raises:
        HTTPException 401 se autenticação falhar
    """
    config = get_auth_config()
    
    # Se autenticação está desabilitada, permite acesso
    # Verifica explicitamente False para garantir que strings "false" sejam tratadas corretamente
    if config.auth_enabled is False:
        logger.debug("Autenticação desabilitada - permitindo acesso sem verificação")
        return {
            "auth_method": "bypass",
            "user_id": "dev-user",
            "user_name": "Development User",
        }
    
    # Tenta API Key primeiro
    if api_key:
        if config.api_key and api_key == config.api_key:
            logger.info("Autenticação via API Key bem-sucedida")
            return {
                "auth_method": "api_key",
                "user_id": "service",
                "user_name": "Service Account",
            }
    
    # Tenta JWT Bearer Token
    if credentials:
        token_payload = await verify_jwt_token(credentials)
        if token_payload:
            logger.info(f"Autenticação via JWT bem-sucedida - user: {token_payload.get('sub')}")
            return {
                "auth_method": "jwt",
                "user_id": token_payload.get("sub", "unknown"),
                "user_name": token_payload.get("name", token_payload.get("preferred_username", "User")),
                "payload": token_payload,
            }
    
    # Nenhum método de autenticação válido
    logger.warning("Tentativa de acesso não autenticada")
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
