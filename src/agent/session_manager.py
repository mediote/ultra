"""
Gerenciamento de sessões MAF por thread_id.

Controla criação, cache e rotação de sessões com limite de turnos configurável.
Usa padrão singleton para garantir que o estado persista entre requests.
"""

import asyncio
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class SessionManager:
    """
    Gerencia sessões MAF mapeadas por thread_id.

    Responsável por:
    - Criar sessões sob demanda (lazy)
    - Rotacionar sessões ao atingir max_turns
    - Controlar turn count por thread
    """

    def __init__(self, max_turns: int) -> None:
        self._sessions: Dict[str, Any] = {}
        self._turn_counts: Dict[str, int] = {}
        self._lock = asyncio.Lock()
        self._max_turns = max_turns

    async def get_or_create(self, thread_id: str, agent: Any) -> Any:
        """
        Retorna a sessão existente ou cria uma nova para o thread_id.

        Se o turn count atingir max_turns, a sessão antiga é descartada
        e uma nova é criada (rotação).
        """
        async with self._lock:
            turn_count = self._turn_counts.get(thread_id, 0)
            if turn_count >= self._max_turns:
                # Rotaciona: descarta sessão antiga
                if thread_id in self._sessions:
                    del self._sessions[thread_id]
                self._turn_counts[thread_id] = 0
                logger.info(
                    "[SESSION] Rotating session for thread_id=%s (turn_count=%d >= max=%d)",
                    thread_id,
                    turn_count,
                    self._max_turns,
                )

            existing = self._sessions.get(thread_id)
            if existing is not None:
                return existing

            created = agent.create_session()
            if asyncio.iscoroutine(created):
                created = await created
            self._sessions[thread_id] = created
            return created

    def increment_turn(self, thread_id: str) -> None:
        """Incrementa o turn count após um run bem-sucedido."""
        count = self._turn_counts.get(thread_id, 0)
        self._turn_counts[thread_id] = count + 1
        logger.debug(
            "[SESSION] thread_id=%s turn_count=%d/%d",
            thread_id,
            self._turn_counts[thread_id],
            self._max_turns,
        )

    def get_turn_count(self, thread_id: str) -> int:
        """Retorna o turn count atual de um thread_id."""
        return self._turn_counts.get(thread_id, 0)


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_instance: Optional[SessionManager] = None


def get_session_manager(max_turns: Optional[int] = None) -> SessionManager:
    """
    Retorna a instância singleton do SessionManager.

    Na primeira chamada, max_turns é obrigatório. Nas seguintes, é ignorado.
    """
    global _instance
    if _instance is None:
        if max_turns is None:
            from src.core.settings import get_settings

            max_turns = get_settings().max_session_turns
        _instance = SessionManager(max_turns=max_turns)
        logger.info("[SESSION] SessionManager created with max_turns=%d", max_turns)
    return _instance


def reset_session_manager() -> None:
    """Reseta o singleton (útil para testes)."""
    global _instance
    _instance = None
