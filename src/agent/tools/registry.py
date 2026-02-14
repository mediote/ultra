"""
OpenAI tool definitions and dispatch layer for the single-agent runtime.
"""

import json
import logging
from typing import Any, Callable, Dict, List

from src.agent.tools.charts import create_plotly_chart
from src.agent.tools.databricks import query_databricks_sql
from src.agent.tools.search import run_search_tool

logger = logging.getLogger(__name__)

TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "ragssma",
            "description": "Busca documentos SSMA na base corporativa.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ragsustentabilidade",
            "description": "Busca documentos ESG/Sustentabilidade na base corporativa.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ragjuridico",
            "description": "Busca documentos juridicos na base corporativa.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "raggmo",
            "description": "Busca documentos de mudancas organizacionais na base corporativa.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "top_k": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_databricks_sql",
            "description": "Executa query SQL read-only no Databricks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "max_rows": {"type": "integer"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_plotly_chart",
            "description": "Cria grafico Plotly com base em dados tabulares.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chart_type": {"type": "string"},
                    "data": {"type": "array", "items": {"type": "object"}},
                    "x_column": {"type": "string"},
                    "y_column": {"type": "string"},
                    "title": {"type": "string"},
                    "x_label": {"type": "string"},
                    "y_label": {"type": "string"},
                    "color_column": {"type": "string"},
                    "group_by": {"type": "string"},
                    "aggregation": {"type": "string"},
                },
                "required": ["chart_type", "data"],
            },
        },
    },
]

SKILL_TO_TOOLS: Dict[str, List[str]] = {
    "general": [],
    "ssma": ["ragssma"],
    "esg": ["ragsustentabilidade"],
    "juridico": ["ragjuridico"],
    "snow": [],
    "gmo": ["raggmo"],
    "volume_margem": ["query_databricks_sql", "create_plotly_chart"],
}


def get_tools_for_skills(skill_names: List[str]) -> List[Dict[str, Any]]:
    allowed = set()
    for skill in skill_names:
        for tool_name in SKILL_TO_TOOLS.get(skill, []):
            allowed.add(tool_name)
    return [tool for tool in TOOL_DEFINITIONS if tool["function"]["name"] in allowed]


def _run_search(name: str, args: Dict[str, Any]) -> Any:
    return run_search_tool(name, query=args["query"], top_k=args.get("top_k"))


def _run_databricks(args: Dict[str, Any]) -> Any:
    return query_databricks_sql(query=args["query"], max_rows=args.get("max_rows", 100))


def _run_plotly(args: Dict[str, Any]) -> Any:
    return create_plotly_chart(
        chart_type=args["chart_type"],
        data=args["data"],
        x_column=args.get("x_column"),
        y_column=args.get("y_column"),
        title=args.get("title"),
        x_label=args.get("x_label"),
        y_label=args.get("y_label"),
        color_column=args.get("color_column"),
        group_by=args.get("group_by"),
        aggregation=args.get("aggregation"),
    )


def execute_tool_call(name: str, arguments_json: str) -> str:
    """
    Dispatches a tool call and returns a JSON string response.
    """
    args = json.loads(arguments_json or "{}")
    try:
        if name in {"ragssma", "ragsustentabilidade", "ragjuridico", "raggmo"}:
            result = _run_search(name, args)
        elif name == "query_databricks_sql":
            result = _run_databricks(args)
        elif name == "create_plotly_chart":
            result = _run_plotly(args)
        else:
            result = {"success": False, "error": f"Unknown tool: {name}"}
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("Tool execution failed for %s: %s", name, exc)
        result = {"success": False, "error": str(exc)}
    return json.dumps(result, ensure_ascii=False)
