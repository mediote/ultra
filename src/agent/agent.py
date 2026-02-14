"""
Single-agent runtime using Azure OpenAI SDK directly.
"""

import asyncio
from copy import deepcopy
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

from src.agent.client import create_openai_client
from src.agent.skill_loader import get_always_apply_rules, get_skill_content
from src.agent.skill_router import classify
from src.agent.tools import (
    clear_plotly_html,
    clear_search_results,
    execute_tool_call,
    get_collected_plotly_html,
    get_collected_search_results,
    get_tools_for_skills,
)
from src.core.settings import get_settings


class AgentRuntime:
    """
    Runtime for a single LLM agent with dynamic rules/skills and function calling.
    """

    _conversations: Dict[str, List[Dict[str, Any]]] = {}
    _lock = asyncio.Lock()

    def __init__(self):
        self.settings = get_settings()
        self.client = create_openai_client()
        self._agent_dir = Path(__file__).resolve().parent

    def _build_system_prompt(self, skills: List[str]) -> str:
        base = get_skill_content("base") or ""
        always = get_always_apply_rules()
        parts = [base] if base else []
        for skill_name in skills:
            content = get_skill_content(skill_name)
            if content:
                parts.append(content)
        return "\n\n".join(parts)

    async def _get_thread_history(self, thread_id: str) -> List[Dict[str, Any]]:
        async with self._lock:
            return deepcopy(self._conversations.get(thread_id, []))

    async def _append_thread_messages(self, thread_id: str, messages: List[Dict[str, str]]) -> None:
        async with self._lock:
            if thread_id not in self._conversations:
                self._conversations[thread_id] = []
            self._conversations[thread_id].extend(messages)
            # Keep context bounded.
            self._conversations[thread_id] = self._conversations[thread_id][-20:]

    @staticmethod
    def _usage_as_dict(usage: Any) -> Dict[str, int]:
        if not usage:
            return {"input_token_count": 0, "output_token_count": 0, "total_token_count": 0}
        prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion = int(getattr(usage, "completion_tokens", 0) or 0)
        total = int(getattr(usage, "total_tokens", 0) or 0)
        if total == 0:
            total = prompt + completion
        return {
            "input_token_count": prompt,
            "output_token_count": completion,
            "total_token_count": total,
        }

    @staticmethod
    def _sum_usage(current: Dict[str, int], increment: Dict[str, int]) -> Dict[str, int]:
        return {
            "input_token_count": current.get("input_token_count", 0)
            + increment.get("input_token_count", 0),
            "output_token_count": current.get("output_token_count", 0)
            + increment.get("output_token_count", 0),
            "total_token_count": current.get("total_token_count", 0)
            + increment.get("total_token_count", 0),
        }

    @staticmethod
    def _build_annotations(search_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        annotations: List[Dict[str, Any]] = []
        seen_titles = set()
        for item in search_results:
            title = (item.get("title") or "").strip()
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)
            content_text = (item.get("content") or "").strip()
            snippet = content_text[:200] + "..." if len(content_text) > 200 else content_text
            annotations.append(
                {
                    "type": "file_citation",
                    "title": title,
                    "url": None,
                    "file_id": None,
                    "snippet": snippet,
                    "start_index": None,
                    "end_index": None,
                }
            )
        return annotations

    async def _run_with_tools(
        self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]
    ) -> Tuple[str, Dict[str, int]]:
        total_usage = {"input_token_count": 0, "output_token_count": 0, "total_token_count": 0}
        max_turns = 12

        for turn in range(max_turns):
            response = await self.client.chat.completions.create(
                model=self.settings.azure_openai_deployment_name,
                messages=messages,
                tools=tools or None,
                tool_choice="auto" if tools else None,
            )

            total_usage = self._sum_usage(total_usage, self._usage_as_dict(response.usage))
            message = response.choices[0].message
            tool_calls = message.tool_calls or []

            if not tool_calls:
                return (message.content or "").strip(), total_usage

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            for tc in tool_calls:
                result_json = execute_tool_call(tc.function.name, tc.function.arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.function.name,
                        "content": result_json,
                    }
                )

        # Última tentativa: forçar resposta sem tools para sintetizar o que já foi obtido
        import logging

        _logger = logging.getLogger(__name__)
        try:
            final_messages = messages + [
                {
                    "role": "user",
                    "content": "IMPORTANTE: Não chame nenhuma ferramenta. Com base nos resultados já obtidos acima, forneça a resposta final ao usuário de forma objetiva. Resuma os dados e conclusões.",
                }
            ]
            response = await self.client.chat.completions.create(
                model=self.settings.azure_openai_deployment_name,
                messages=final_messages,
                tools=tools or None,
                tool_choice="auto" if tools else None,
            )
            total_usage = self._sum_usage(total_usage, self._usage_as_dict(response.usage))
            msg = response.choices[0].message
            # Se mesmo assim veio tool_call, ignorar e extrair content
            final = (msg.content or "").strip()
            if final:
                return final, total_usage
            _logger.warning("Forced final turn returned empty content")
        except Exception as exc:  # pylint: disable=broad-exception-caught
            _logger.error("Forced final turn failed: %s", exc)

        return (
            "Não foi possível concluir a resposta após múltiplas chamadas de ferramenta.",
            total_usage,
        )

    async def run(self, message: str, thread_id: str) -> Dict[str, Any]:
        """
        Runs one turn and returns the final response payload.
        """
        clear_search_results()
        clear_plotly_html()

        skills, _ = classify(message)
        tools = get_tools_for_skills(skills)
        system_prompt = self._build_system_prompt(skills)
        thread_history = await self._get_thread_history(thread_id)

        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(thread_history)
        messages.append({"role": "user", "content": message})

        final_text, usage_dict = await self._run_with_tools(messages=messages, tools=tools)

        # Se caiu no fallback de erro mas temos gráfico ou busca, usar mensagem amigável
        fallback_msg = "Não foi possível concluir a resposta após múltiplas chamadas de ferramenta."
        if final_text == fallback_msg:
            if get_collected_plotly_html():
                final_text = "A análise foi concluída. Segue o gráfico abaixo."
            elif get_collected_search_results():
                final_text = "A busca foi concluída. Seguem os resultados encontrados."

        await self._append_thread_messages(
            thread_id=thread_id,
            messages=[
                {"role": "user", "content": message},
                {"role": "assistant", "content": final_text},
            ],
        )

        return {
            "role": "assistant",
            "author_name": "Ultra",
            "text": final_text,
            "thread_id": thread_id,
            "usage": usage_dict,
            "annotations": self._build_annotations(get_collected_search_results()),
            "html_content": (get_collected_plotly_html() or [None])[0],
        }

    async def stream(
        self, message: str, thread_id: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Streams events using the same response format expected by SSE route.
        """
        result = await self.run(message=message, thread_id=thread_id)
        yield {"event": "thread_id", "data": {"thread_id": thread_id}}
        yield {"event": "author", "data": {"author_name": result["author_name"]}}

        text = result["text"] or ""
        chunk_size = 30
        for i in range(0, len(text), chunk_size):
            yield {"event": "chunk", "data": {"text": text[i : i + chunk_size]}}

        usage = result.get("usage") or {}
        yield {
            "event": "usage",
            "data": {
                "prompt_tokens": usage.get("input_token_count", 0),
                "completion_tokens": usage.get("output_token_count", 0),
                "total_tokens": usage.get("total_token_count", 0),
            },
        }

        annotations = result.get("annotations") or []
        if annotations:
            yield {"event": "annotations", "data": {"annotations": annotations}}

        html_content = result.get("html_content")
        if html_content:
            yield {"event": "html_content", "data": {"html": html_content}}

        yield {"event": "done", "data": {}}
