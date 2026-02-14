"""
Plotly chart helper for the single-agent runtime.
"""

import logging
from contextvars import ContextVar
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.express as px

logger = logging.getLogger(__name__)

_collected_plotly_html: ContextVar[List[str]] = ContextVar("_collected_plotly_html")


def clear_plotly_html() -> None:
    _collected_plotly_html.set([])


def get_collected_plotly_html() -> List[str]:
    try:
        return _collected_plotly_html.get()
    except LookupError:
        return []


def create_plotly_chart(
    chart_type: str,
    data: List[Dict[str, Any]],
    x_column: Optional[str] = None,
    y_column: Optional[str] = None,
    title: Optional[str] = None,
    x_label: Optional[str] = None,
    y_label: Optional[str] = None,
    color_column: Optional[str] = None,
    group_by: Optional[str] = None,
    aggregation: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates a Plotly chart and captures HTML in context for SSE delivery.
    """
    try:
        if not data:
            raise ValueError("Dados não podem estar vazios")

        df = pd.DataFrame(data)
        if aggregation and group_by and y_column:
            agg_func = {
                "sum": "sum",
                "mean": "mean",
                "count": "count",
                "max": "max",
                "min": "min",
            }.get(aggregation.lower(), "sum")
            df = df.groupby(group_by)[y_column].agg(agg_func).reset_index()
            df.columns = [group_by, y_column]

        chart_type_norm = chart_type.lower()
        fig = None

        if chart_type_norm == "bar":
            if not x_column or not y_column:
                raise ValueError("Gráficos de barras requerem x_column e y_column")
            fig = px.bar(
                df,
                x=x_column,
                y=y_column,
                color=color_column,
                title=title or f"Gráfico de Barras: {y_column} por {x_column}",
                labels={x_column: x_label or x_column, y_column: y_label or y_column},
            )
        elif chart_type_norm == "line":
            if not x_column or not y_column:
                raise ValueError("Gráficos de linha requerem x_column e y_column")
            fig = px.line(
                df,
                x=x_column,
                y=y_column,
                color=color_column,
                title=title or f"Gráfico de Linha: {y_column} por {x_column}",
                labels={x_column: x_label or x_column, y_column: y_label or y_column},
            )
        elif chart_type_norm == "scatter":
            if not x_column or not y_column:
                raise ValueError("Gráficos de dispersão requerem x_column e y_column")
            fig = px.scatter(
                df,
                x=x_column,
                y=y_column,
                color=color_column,
                title=title or f"Gráfico de Dispersão: {y_column} vs {x_column}",
                labels={x_column: x_label or x_column, y_column: y_label or y_column},
            )
        elif chart_type_norm == "pie":
            if not x_column or not y_column:
                raise ValueError("Gráficos de pizza requerem x_column e y_column")
            fig = px.pie(
                df,
                names=x_column,
                values=y_column,
                title=title or f"Gráfico de Pizza: Distribuição de {y_column}",
            )
        elif chart_type_norm == "histogram":
            if not y_column:
                raise ValueError("Histogramas requerem y_column")
            fig = px.histogram(
                df,
                x=y_column,
                color=color_column,
                title=title or f"Histograma: Distribuição de {y_column}",
                labels={y_column: y_label or y_column},
            )
        elif chart_type_norm == "box":
            if not y_column:
                raise ValueError("Box plots requerem y_column")
            fig = px.box(
                df,
                x=x_column,
                y=y_column,
                color=color_column,
                title=title or f"Box Plot: {y_column}",
                labels={x_column: x_label or x_column, y_column: y_label or y_column},
            )
        else:
            raise ValueError(
                "Tipo de gráfico não suportado. Use: bar, line, scatter, pie, histogram, box."
            )

        fig.update_layout(
            template="plotly_white",
            font=dict(size=12),
            height=500,
            showlegend=True if color_column else None,
        )
        html_str = fig.to_html(include_plotlyjs="cdn", div_id="plotly-chart")

        try:
            current = _collected_plotly_html.get()
            current.append(html_str)
        except LookupError:
            _collected_plotly_html.set([html_str])

        return {
            "success": True,
            "chart_type": chart_type,
            "title": title or f"Gráfico {chart_type}",
            "data_points": len(df),
            "html": html_str,
            "message": f"Gráfico {chart_type} gerado com sucesso com {len(df)} pontos de dados",
        }
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("Erro ao criar gráfico: %s", exc)
        return {
            "success": False,
            "error": str(exc),
            "message": f"Erro ao gerar gráfico: {exc}",
        }
