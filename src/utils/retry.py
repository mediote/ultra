"""
Utilitários para retry com backoff exponencial para erros de rate limit
"""

import asyncio
import logging
from typing import AsyncIterator, Callable, TypeVar

from agent_framework.exceptions import ServiceResponseException
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


def is_rate_limit_error(exception: Exception) -> bool:
    """
    Verifica se a exceção é um erro de rate limit (429).

    Args:
        exception: Exceção a verificar

    Returns:
        True se for erro 429, False caso contrário
    """
    if isinstance(exception, ServiceResponseException):
        # Tenta acessar error_code de diferentes formas
        error_code = getattr(exception, "error_code", None)
        if error_code == 429:
            return True
        
        # Verifica também no atributo status_code se existir
        status_code = getattr(exception, "status_code", None)
        if status_code == 429:
            return True
        
        # Verifica na mensagem de erro completa
        error_message = str(exception).lower()
        error_repr = repr(exception).lower()
        
        # Verifica múltiplos padrões
        rate_limit_patterns = [
            "429",
            "too many requests",
            "rate limit",
            "too_many_requests",
        ]
        
        for pattern in rate_limit_patterns:
            if pattern in error_message or pattern in error_repr:
                logger.debug(
                    f"Rate limit detectado via padrão '{pattern}': {exception}"
                )
                return True
        
        # Verifica se há um dicionário de erro com código 429
        if hasattr(exception, "error") and isinstance(exception.error, dict):
            error_dict = exception.error
            if error_dict.get("code") == "too_many_requests":
                return True
            if "429" in str(error_dict):
                return True
    
    return False


@retry(
    retry=retry_if_exception_type(ServiceResponseException),
    wait=wait_exponential(multiplier=1, min=2, max=60),
    stop=stop_after_attempt(5),
    reraise=True,
)
async def retry_on_rate_limit(
    func: Callable,
    *args,
    **kwargs,
) -> T:
    """
    Executa uma função com retry automático para erros de rate limit (429).

    Usa backoff exponencial:
    - Tentativa 1: espera 2 segundos
    - Tentativa 2: espera 4 segundos
    - Tentativa 3: espera 8 segundos
    - Tentativa 4: espera 16 segundos
    - Tentativa 5: espera até 60 segundos (máximo)

    Args:
        func: Função async a executar
        *args: Argumentos posicionais para a função
        **kwargs: Argumentos nomeados para a função

    Returns:
        Resultado da função

    Raises:
        ServiceResponseException: Se todas as tentativas falharem
    """
    try:
        return await func(*args, **kwargs)
    except ServiceResponseException as e:
        if is_rate_limit_error(e):
            logger.warning(
                f"Rate limit detectado (429). Tentando novamente... "
                f"Erro: {str(e)}"
            )
        raise


async def retry_async_generator(
    generator_func: Callable[..., AsyncIterator[T]],
    *args,
    **kwargs,
) -> AsyncIterator[T]:
    """
    Executa um gerador async com retry para erros de rate limit.

    Para geradores async, precisamos capturar erros durante a iteração
    e fazer retry da função geradora completa.

    Args:
        generator_func: Função que retorna um AsyncIterator
        *args: Argumentos posicionais para a função
        **kwargs: Argumentos nomeados para a função

    Yields:
        Itens do gerador

    Raises:
        ServiceResponseException: Se todas as tentativas falharem
    """
    max_attempts = 5
    attempt = 0
    wait_time = 2

    while attempt < max_attempts:
        try:
            async for item in generator_func(*args, **kwargs):
                yield item
            # Se chegou aqui, o gerador terminou com sucesso
            return
        except ServiceResponseException as e:
            if not is_rate_limit_error(e):
                # Não é erro de rate limit, re-raise imediatamente
                raise

            attempt += 1
            if attempt >= max_attempts:
                logger.error(
                    f"Rate limit persistente após {max_attempts} tentativas. "
                    f"Erro: {str(e)}"
                )
                raise

            logger.warning(
                f"Rate limit detectado durante iteração (tentativa {attempt}/"
                f"{max_attempts}). Aguardando {wait_time}s antes de retry..."
            )
            await asyncio.sleep(wait_time)
            # Backoff exponencial: 2, 4, 8, 16, 32 (máximo 60)
            wait_time = min(wait_time * 2, 60)
        except Exception as e:
            # Outros erros não devem ser retentados
            logger.error(f"Erro não relacionado a rate limit: {str(e)}")
            raise
