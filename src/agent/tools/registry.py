"""
MAF tool registry for the single-agent runtime.
"""

from typing import Annotated, Any, Callable, Dict, List, Optional

from agent_framework import tool
from pydantic import Field

from src.agent.skill_loader import get_skill_to_tools
from src.agent.tools.charts import create_plotly_chart as create_plotly_chart_impl
from src.agent.tools.databricks import query_databricks_sql as query_databricks_sql_impl
from src.agent.tools.search import run_search_tool


@tool(
    name="ragssma",
    description="Busca documentos SSMA na base corporativa.",
    approval_mode="never_require",
)
def ragssma(
    query: Annotated[str, Field(description="Consulta para busca SSMA")],
    top_k: Annotated[Optional[int], Field(description="Quantidade maxima de resultados")] = None,
) -> List[Dict[str, Any]]:
    return run_search_tool("ragssma", query=query, top_k=top_k)


@tool(
    name="ragsustentabilidade",
    description="Busca documentos ESG/Sustentabilidade na base corporativa.",
    approval_mode="never_require",
)
def ragsustentabilidade(
    query: Annotated[str, Field(description="Consulta para busca ESG")],
    top_k: Annotated[Optional[int], Field(description="Quantidade maxima de resultados")] = None,
) -> List[Dict[str, Any]]:
    return run_search_tool("ragsustentabilidade", query=query, top_k=top_k)


@tool(
    name="ragjuridico",
    description="Busca documentos juridicos na base corporativa.",
    approval_mode="never_require",
)
def ragjuridico(
    query: Annotated[str, Field(description="Consulta para busca juridica")],
    top_k: Annotated[Optional[int], Field(description="Quantidade maxima de resultados")] = None,
) -> List[Dict[str, Any]]:
    return run_search_tool("ragjuridico", query=query, top_k=top_k)


@tool(
    name="raggmo",
    description="Busca documentos de mudancas organizacionais na base corporativa.",
    approval_mode="never_require",
)
def raggmo(
    query: Annotated[str, Field(description="Consulta para busca GMO")],
    top_k: Annotated[Optional[int], Field(description="Quantidade maxima de resultados")] = None,
) -> List[Dict[str, Any]]:
    return run_search_tool("raggmo", query=query, top_k=top_k)


@tool(
    name="query_databricks_sql",
    description=(
        "Executa query SQL read-only no Databricks. "
        "Retorna {success, rows, columns, row_count}. Use 'rows' para create_plotly_chart."
    ),
    approval_mode="never_require",
)
def query_databricks_sql(
    query: Annotated[str, Field(description="Query SQL de leitura")],
    max_rows: Annotated[int, Field(description="Numero maximo de linhas de retorno")] = 100,
) -> Dict[str, Any]:
    return query_databricks_sql_impl(query=query, max_rows=max_rows)


@tool(
    name="create_plotly_chart",
    description=(
        "Cria grafico Plotly com dados tabulares. "
        "Em 'data', passe o campo 'rows' do resultado de query_databricks_sql."
    ),
    approval_mode="never_require",
)
def create_plotly_chart(
    chart_type: Annotated[
        str, Field(description="Tipo de grafico: bar, line, pie, scatter, histogram ou box")
    ],
    data: Annotated[List[Dict[str, Any]], Field(description="Array de objetos com dados")],
    x_column: Annotated[Optional[str], Field(description="Coluna para eixo X/categorias")] = None,
    y_column: Annotated[Optional[str], Field(description="Coluna para eixo Y/valores")] = None,
    title: Annotated[Optional[str], Field(description="Titulo do grafico")] = None,
    x_label: Annotated[Optional[str], Field(description="Label do eixo X")] = None,
    y_label: Annotated[Optional[str], Field(description="Label do eixo Y")] = None,
    color_column: Annotated[Optional[str], Field(description="Coluna para agrupamento por cor")] = None,
    group_by: Annotated[Optional[str], Field(description="Coluna de agrupamento para agregacao")] = None,
    aggregation: Annotated[Optional[str], Field(description="Funcao de agregacao: sum, mean, count, max, min")] = None,
) -> Dict[str, Any]:
    return create_plotly_chart_impl(
        chart_type=chart_type,
        data=data,
        x_column=x_column,
        y_column=y_column,
        title=title,
        x_label=x_label,
        y_label=y_label,
        color_column=color_column,
        group_by=group_by,
        aggregation=aggregation,
    )


TOOL_BY_NAME: Dict[str, Callable[..., Any]] = {
    "ragssma": ragssma,
    "ragsustentabilidade": ragsustentabilidade,
    "ragjuridico": ragjuridico,
    "raggmo": raggmo,
    "query_databricks_sql": query_databricks_sql,
    "create_plotly_chart": create_plotly_chart,
}


def get_tools_for_skills(skill_names: List[str]) -> List[Callable[..., Any]]:
    skill_to_tools = get_skill_to_tools()
    allowed_names = set()
    for skill in skill_names:
        for tool_name in skill_to_tools.get(skill, []):
            allowed_names.add(tool_name)
    return [tool_fn for name, tool_fn in TOOL_BY_NAME.items() if name in allowed_names]
