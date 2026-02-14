"""
Keyword-based skill router for the single-agent runtime.
"""

from typing import Dict, List, Set, Tuple

SKILL_MAP: Dict[str, Dict[str, List[str]]] = {
    "ssma": {
        "keywords": [
            "ssma",
            "epi",
            "epis",
            "segurança",
            "seguranca",
            "acidente",
            "incidente",
            "norma",
            "emergência",
            "emergencia",
            "treinamento",
        ],
        "tools": ["ragssma"],
    },
    "esg": {
        "keywords": [
            "esg",
            "sustentabilidade",
            "ambiental",
            "social",
            "governança",
            "governanca",
            "reciclagem",
            "resíduos",
            "residuos",
        ],
        "tools": ["ragsustentabilidade"],
    },
    "juridico": {
        "keywords": [
            "jurídico",
            "juridico",
            "legal",
            "cláusula",
            "clausula",
            "contrato",
            "conformidade",
            "regulatório",
            "regulatorio",
        ],
        "tools": ["ragjuridico"],
    },
    "snow": {
        "keywords": [
            "snow",
            "servicenow",
            "chamado",
            "chamados",
            "ti",
            "incidente de ti",
            "catálogo de serviços",
            "catalogo de servicos",
        ],
        "tools": [],
    },
    "gmo": {
        "keywords": [
            "gmo",
            "mudança",
            "mudanca",
            "mudanças organizacionais",
            "mudancas organizacionais",
            "transformação",
            "transformacao",
        ],
        "tools": ["raggmo"],
    },
    "volume_margem": {
        "keywords": [
            "volume",
            "margem",
            "vendas",
            "comercial",
            "receita",
            "databricks",
            "gráfico",
            "grafico",
            "plotly",
            "performance",
            "clientes",
            "market share",
        ],
        "tools": ["query_databricks_sql", "create_plotly_chart"],
    },
}

GENERAL_KEYWORDS = [
    "oi",
    "olá",
    "ola",
    "bom dia",
    "boa tarde",
    "boa noite",
    "obrigado",
    "obrigada",
    "tchau",
    "capacidade",
    "capacidades",
    "como funciona",
    "quem são os agentes",
    "quem sao os agentes",
    "hub de demandas",
]


def classify(message: str) -> Tuple[List[str], List[str]]:
    """
    Classifies a user message into one or more skills and allowed tools.
    """
    normalized = (message or "").strip().lower()
    if not normalized:
        return ["general"], []

    matched_skills: List[str] = []
    matched_tools: Set[str] = set()

    for skill_name, config in SKILL_MAP.items():
        for kw in config["keywords"]:
            if kw in normalized:
                matched_skills.append(skill_name)
                for tool_name in config.get("tools", []):
                    matched_tools.add(tool_name)
                break

    if not matched_skills:
        if any(kw in normalized for kw in GENERAL_KEYWORDS):
            return ["general"], []
        return ["general"], []

    # Keep stable order and include general first for conversational context.
    deduped = []
    seen = set()
    for skill in ["general"] + matched_skills:
        if skill not in seen:
            deduped.append(skill)
            seen.add(skill)
    return deduped, sorted(matched_tools)
