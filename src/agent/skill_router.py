"""
Keyword-based skill router for the single-agent runtime.
Uses skill_loader for dynamic SKILL_MAP and GENERAL_KEYWORDS.
"""

from typing import List, Set, Tuple

from src.agent.skill_loader import get_general_keywords, get_skill_map


def classify(message: str) -> Tuple[List[str], List[str]]:
    """
    Classifies a user message into one or more skills and allowed tools.
    """
    normalized = (message or "").strip().lower()
    if not normalized:
        return ["general"], []

    skill_map = get_skill_map()
    general_keywords = get_general_keywords()

    matched_skills: List[str] = []
    matched_tools: Set[str] = set()

    for skill_name, config in skill_map.items():
        for kw in config["keywords"]:
            if kw in normalized:
                matched_skills.append(skill_name)
                for tool_name in config.get("tools", []):
                    matched_tools.add(tool_name)
                break

    if not matched_skills:
        if any(kw in normalized for kw in general_keywords):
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
