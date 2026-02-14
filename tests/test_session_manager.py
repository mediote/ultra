"""
Testes unitários do SessionManager — rotação de sessão por MAX_SESSION_TURNS.
"""

import asyncio

import pytest

from src.agent.session_manager import SessionManager, reset_session_manager


class FakeSession:
    """Sessão fake com ID para rastrear instâncias."""

    _counter = 0

    def __init__(self):
        FakeSession._counter += 1
        self.id = FakeSession._counter

    def __repr__(self):
        return f"FakeSession(id={self.id})"


class FakeAgent:
    """Agent fake que cria FakeSessions."""

    def create_session(self):
        return FakeSession()


@pytest.fixture(autouse=True)
def _reset():
    """Reseta estado global entre testes."""
    FakeSession._counter = 0
    reset_session_manager()
    yield
    reset_session_manager()


@pytest.mark.asyncio
async def test_session_created_on_first_call():
    """Primeira chamada cria uma sessão nova."""
    sm = SessionManager(max_turns=3)
    agent = FakeAgent()

    session = await sm.get_or_create("thread-1", agent)

    assert session is not None
    assert session.id == 1
    assert sm.get_turn_count("thread-1") == 0


@pytest.mark.asyncio
async def test_same_session_returned_within_max_turns():
    """Sessão é reutilizada enquanto turn_count < max_turns."""
    sm = SessionManager(max_turns=3)
    agent = FakeAgent()

    session_1 = await sm.get_or_create("thread-1", agent)
    sm.increment_turn("thread-1")  # turn 1

    session_2 = await sm.get_or_create("thread-1", agent)
    sm.increment_turn("thread-1")  # turn 2

    session_3 = await sm.get_or_create("thread-1", agent)
    sm.increment_turn("thread-1")  # turn 3

    # Todas devem ser a mesma sessão
    assert session_1 is session_2
    assert session_2 is session_3
    assert session_1.id == 1
    assert sm.get_turn_count("thread-1") == 3


@pytest.mark.asyncio
async def test_session_rotates_at_max_turns():
    """Sessão é rotacionada quando turn_count >= max_turns."""
    sm = SessionManager(max_turns=3)
    agent = FakeAgent()

    # 3 turnos com sessão 1
    session_1 = await sm.get_or_create("thread-1", agent)
    sm.increment_turn("thread-1")  # turn 1
    sm.increment_turn("thread-1")  # turn 2
    sm.increment_turn("thread-1")  # turn 3 (== max_turns)

    assert sm.get_turn_count("thread-1") == 3

    # Próxima chamada deve rotacionar
    session_2 = await sm.get_or_create("thread-1", agent)

    assert session_2 is not session_1
    assert session_2.id == 2  # nova sessão
    assert sm.get_turn_count("thread-1") == 0  # contador resetou


@pytest.mark.asyncio
async def test_rotation_cycle_repeats():
    """Rotação acontece novamente após mais max_turns turnos."""
    sm = SessionManager(max_turns=3)
    agent = FakeAgent()

    # Ciclo 1: 3 turnos
    s1 = await sm.get_or_create("thread-1", agent)
    for _ in range(3):
        sm.increment_turn("thread-1")

    # Ciclo 2: rotação + 3 turnos
    s2 = await sm.get_or_create("thread-1", agent)
    assert s2 is not s1
    for _ in range(3):
        sm.increment_turn("thread-1")

    # Ciclo 3: rotação novamente
    s3 = await sm.get_or_create("thread-1", agent)
    assert s3 is not s2
    assert s3.id == 3


@pytest.mark.asyncio
async def test_different_threads_independent():
    """Threads diferentes têm sessões e counters independentes."""
    sm = SessionManager(max_turns=3)
    agent = FakeAgent()

    sa = await sm.get_or_create("thread-A", agent)
    sm.increment_turn("thread-A")
    sm.increment_turn("thread-A")
    sm.increment_turn("thread-A")  # A está em 3

    sb = await sm.get_or_create("thread-B", agent)
    sm.increment_turn("thread-B")  # B está em 1

    assert sa.id != sb.id
    assert sm.get_turn_count("thread-A") == 3
    assert sm.get_turn_count("thread-B") == 1

    # A rotaciona, B não
    sa2 = await sm.get_or_create("thread-A", agent)
    sb2 = await sm.get_or_create("thread-B", agent)

    assert sa2 is not sa  # rotacionou
    assert sb2 is sb  # mesma sessão


@pytest.mark.asyncio
async def test_turn_count_zero_for_unknown_thread():
    """Thread desconhecido tem turn_count 0."""
    sm = SessionManager(max_turns=3)
    assert sm.get_turn_count("unknown") == 0
