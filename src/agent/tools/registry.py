"""
OpenAI tool definitions and dispatch layer for the single-agent runtime.
"""

import json
import logging
from typing import Any, Callable, Dict, List

from src.agent.skill_loader import get_skill_to_tools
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
            "description": "Executa query SQL read-only no Databricks. Retorna {success, rows: [{col: val, ...}], columns, row_count}. Use 'rows' para create_plotly_chart.",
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
            "description": "Cria grafico Plotly. OBRIGATORIO: passe em 'data' o campo 'rows' do resultado de query_databricks_sql (array de objetos). Use chart_type: bar para rankings, pie para proporcoes, line para series. x_column e y_column = nomes exatos das colunas em data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chart_type": {"type": "string", "description": "bar, line, pie, scatter, histogram ou box"},
                    "data": {"type": "array", "items": {"type": "object"}, "description": "Array de objetos com os dados (ex: resultado da query SQL)"},
                    "x_column": {"type": "string", "description": "Nome da coluna para eixo X ou categorias"},
                    "y_column": {"type": "string", "description": "Nome da coluna para eixo Y ou valores"},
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

def get_tools_for_skills(skill_names: List[str]) -> List[Dict[str, Any]]:
    skill_to_tools = get_skill_to_tools()
    allowed = set()
    for skill in skill_names:
        for tool_name in skill_to_tools.get(skill, []):
            allowed.add(tool_name)
    return [tool for tool in TOOL_DEFINITIONS if tool["function"]["name"] in allowed]


def _run_search(name: str, args: Dict[str, Any]) -> Any:
    return run_search_tool(name, query=args["query"], top_k=args.get("top_k"))


def _run_databricks(args: Dict[str, Any]) -> Any:
    return query_databricks_sql(query=args["query"], max_rows=args.get("max_rows", 100))


def _run_plotly(args: Dict[str, Any]) -> Any:
    data = args.get("data")
    chart_type = args.get("chart_type", "bar")
    if data is None:
        return {
            "success": False,
            "error": "Parametro 'data' obrigatorio. Passe o array de objetos retornado pela query_databricks_sql.",
            "message": "E necessario passar os dados da query em 'data' para gerar o grafico.",
        }
    if not isinstance(data, list):
        return {
            "success": False,
            "error": f"'data' deve ser um array de objetos, recebido: {type(data).__name__}",
            "message": "O parametro data deve ser uma lista de objetos (ex: resultado da query SQL).",
        }
    return create_plotly_chart(
        chart_type=chart_type,
        data=data,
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
