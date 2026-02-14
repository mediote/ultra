"""
Databricks SQL helper for the single-agent runtime.
"""

import logging
from typing import Any, Dict, Optional

from databricks import sql

from src.core.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _get_connection():
    if not all(
        [
            settings.databricks_server_hostname,
            settings.databricks_http_path,
            settings.databricks_access_token,
        ]
    ):
        raise ValueError(
            "Configurações do Databricks não encontradas. "
            "Configure DATABRICKS_SERVER_HOSTNAME, DATABRICKS_HTTP_PATH e DATABRICKS_ACCESS_TOKEN."
        )

    return sql.connect(
        server_hostname=settings.databricks_server_hostname,
        http_path=settings.databricks_http_path,
        access_token=settings.databricks_access_token,
    )


def query_databricks_sql(query: str, max_rows: int = 100) -> Dict[str, Any]:
    """
    Executes a read-only query in Databricks SQL Warehouse.
    """
    max_rows = min(max(max_rows, 1), 1000)
    connection: Optional[Any] = None
    cursor: Optional[Any] = None

    try:
        logger.info("[DATABRICKS] Running query: %s", query[:100])
        connection = _get_connection()
        cursor = connection.cursor()
        cursor.execute(query)

        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows_data = cursor.fetchmany(max_rows)
        rows = []

        for row in rows_data:
            row_dict = {}
            for i, col_name in enumerate(columns):
                value = row[i]
                if value is not None and not isinstance(value, (str, int, float, bool, type(None))):
                    value = str(value)
                row_dict[col_name] = value
            rows.append(row_dict)

        return {
            "success": True,
            "rows": rows,
            "columns": columns,
            "row_count": len(rows),
            "query": query,
        }
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.error("[DATABRICKS] Query error: %s", exc)
        return {"success": False, "error": str(exc), "query": query}
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:  # pylint: disable=broad-exception-caught
                logger.warning("[DATABRICKS] Failed to close cursor")
        if connection:
            try:
                connection.close()
            except Exception:  # pylint: disable=broad-exception-caught
                logger.warning("[DATABRICKS] Failed to close connection")
