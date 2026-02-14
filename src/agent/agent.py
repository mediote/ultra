"""
Single-agent runtime — orquestração de execução (run/stream).

Delega responsabilidades específicas para módulos especializados:
- usage_parser: parsing de token usage
- response_processor: extração de texto, search results, annotations
- session_manager: gerenciamento de sessões MAF
"""

import logging
from typing import Any, AsyncGenerator, Dict, List

from src.agent.client import create_maf_client
from src.agent.response_processor import (
    build_annotations,
    clean_text,
    extract_search_results,
    extract_text,
    merge_search_results,
    requires_rag_guardrail,
)
from src.agent.session_manager import get_session_manager
from src.agent.skill_loader import get_skill_content
from src.agent.skill_router import classify
from src.agent.tools import (
    clear_plotly_html,
    clear_search_results,
    get_collected_plotly_html,
    get_collected_search_results,
    get_tools_for_skills,
)
from src.agent.usage_parser import extract_usage

logger = logging.getLogger(__name__)


class AgentRuntime:
    """
    Runtime para o agente único com rules/skills dinâmicas e function calling.

    O agente é recriado por chamada com as instruções e tools corretas para
    as skills classificadas, pois o MAF vincula tools/instructions na criação.
    """

    def __init__(self) -> None:
        self._client = create_maf_client()
        self._session_manager = get_session_manager()

    # ------------------------------------------------------------------
    # Construção do agente
    # ------------------------------------------------------------------

    @staticmethod
    def _build_system_prompt(skills: List[str]) -> str:
        """Monta o system prompt combinando base + skills selecionadas."""
        base = get_skill_content("base") or ""
        parts = [base] if base else []
        for skill_name in skills:
            content = get_skill_content(skill_name)
            if content:
                parts.append(content)
        return "\n\n".join(parts)

    def _create_agent(self, system_prompt: str, tools: List[Any]) -> Any:
        """Cria uma instância do agente MAF com prompt e tools."""
        tool_names = [
            getattr(t, "__name__", None) or getattr(t, "name", "?") for t in (tools or [])
        ]
        logger.info("[AGENT] Creating agent with %d tools: %s", len(tool_names), tool_names)
        kwargs: Dict[str, Any] = {
            "name": "Ultra",
            "instructions": system_prompt,
            "default_options": {"truncation": "auto"},
        }
        if tools:
            kwargs["tools"] = tools
        return self._client.as_agent(**kwargs)

    # ------------------------------------------------------------------
    # Preparação comum (run e stream)
    # ------------------------------------------------------------------

    async def _prepare(self, message: str, thread_id: str) -> Dict[str, Any]:
        """
        Prepara a execução: classifica skills, carrega tools, cria agente e sessão.

        Retorna dict com agent, session, tools, skills para uso no run/stream.
        """
        clear_search_results()
        clear_plotly_html()

        skills, _ = classify(message)
        logger.info("[RUN] skills=%s thread_id=%s message=%s", skills, thread_id, message[:80])

        tools = get_tools_for_skills(skills)
        system_prompt = self._build_system_prompt(skills)
        agent = self._create_agent(system_prompt, tools)
        session = await self._session_manager.get_or_create(thread_id, agent)

        return {"agent": agent, "session": session, "tools": tools, "skills": skills}

    # ------------------------------------------------------------------
    # Montagem do resultado final
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_final_text(text: str, tools: List[Any], search_results: List[Dict[str, Any]]) -> str:
        """Determina o texto final, aplicando fallbacks e RAG guardrail."""
        is_rag = requires_rag_guardrail(tools)

        if is_rag and not search_results:
            return (
                "Não posso responder com segurança, pois não encontrei evidências "
                "suficientes na base RAG disponível."
            )

        if text:
            return text

        if get_collected_plotly_html():
            return "A análise foi concluída. Segue o gráfico abaixo."
        if search_results:
            return "A busca foi concluída. Seguem os resultados encontrados."

        return "Não foi possível concluir a resposta."

    @staticmethod
    def _collect_search_results(response: Any) -> List[Dict[str, Any]]:
        """Coleta e mescla search results do ContextVar e da resposta."""
        return merge_search_results(
            get_collected_search_results(),
            extract_search_results(response),
        )

    # ------------------------------------------------------------------
    # Execução síncrona
    # ------------------------------------------------------------------

    async def run(self, message: str, thread_id: str) -> Dict[str, Any]:
        """Executa um turno e retorna o payload final."""
        ctx = await self._prepare(message, thread_id)

        response = await ctx["agent"].run(message, session=ctx["session"])

        final_text = clean_text(extract_text(response))
        usage_dict = extract_usage(response)
        search_results = self._collect_search_results(response)

        logger.info("[RUN] text_len=%d usage=%s", len(final_text), usage_dict)

        final_text = self._resolve_final_text(final_text, ctx["tools"], search_results)
        self._session_manager.increment_turn(thread_id)

        return {
            "role": "assistant",
            "author_name": "Ultra",
            "text": final_text,
            "thread_id": thread_id,
            "usage": usage_dict,
            "annotations": build_annotations(search_results),
            "html_content": (get_collected_plotly_html() or [None])[0],
        }

    # ------------------------------------------------------------------
    # Execução com streaming (SSE)
    # ------------------------------------------------------------------

    async def stream(
        self, message: str, thread_id: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Streams events no formato esperado pela rota SSE."""
        yield {"event": "thread_id", "data": {"thread_id": thread_id}}
        yield {"event": "author", "data": {"author_name": "Ultra"}}

        ctx = await self._prepare(message, thread_id)

        streamed_parts: List[str] = []
        response_stream = ctx["agent"].run(message, session=ctx["session"], stream=True)

        async for update in response_stream:
            update_text = getattr(update, "text", "") or ""
            if update_text:
                streamed_parts.append(update_text)

        final_response = await response_stream.get_final_response()
        final_text = clean_text(extract_text(final_response))
        usage = extract_usage(final_response)
        search_results = self._collect_search_results(final_response)

        # Texto principal
        is_rag = requires_rag_guardrail(ctx["tools"])
        if is_rag and not search_results:
            yield {
                "event": "chunk",
                "data": {
                    "text": (
                        "Não posso responder com segurança, pois não encontrei evidências "
                        "suficientes na base RAG disponível."
                    )
                },
            }
        elif final_text:
            yield {"event": "chunk", "data": {"text": final_text}}
        elif streamed_parts:
            yield {"event": "chunk", "data": {"text": "".join(streamed_parts)}}
        elif get_collected_plotly_html():
            yield {
                "event": "chunk",
                "data": {"text": "A análise foi concluída. Segue o gráfico abaixo."},
            }
        elif search_results:
            yield {
                "event": "chunk",
                "data": {"text": "A busca foi concluída. Seguem os resultados encontrados."},
            }

        # Usage
        yield {
            "event": "usage",
            "data": {
                "prompt_tokens": usage.get("input_token_count", 0),
                "completion_tokens": usage.get("output_token_count", 0),
                "total_tokens": usage.get("total_token_count", 0),
            },
        }

        # Annotations
        annotations = build_annotations(search_results)
        if annotations:
            yield {"event": "annotations", "data": {"annotations": annotations}}

        # HTML (charts)
        html_content = (get_collected_plotly_html() or [None])[0]
        if html_content:
            yield {"event": "html_content", "data": {"html": html_content}}

        self._session_manager.increment_turn(thread_id)

        yield {"event": "done", "data": {}}
