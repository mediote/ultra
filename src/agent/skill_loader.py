"""
Dynamic skill loader that reads .md files with YAML frontmatter.
Builds SKILL_MAP and SKILL_TO_TOOLS from file metadata (no hardcoded config).
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = None


def _get_logger():
    global logger
    if logger is None:
        import logging
        logger = logging.getLogger(__name__)
    return logger


def _parse_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
    """
    Extracts YAML frontmatter and body from markdown content.
    Returns (frontmatter_dict, body_str).
    """
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    if not match:
        return {}, content.strip()

    yaml_block = match.group(1).strip()
    body = match.group(2).strip()

    frontmatter: Dict[str, Any] = {}
    for line in yaml_block.split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()

        if key in ("keywords", "tools"):
            frontmatter[key] = [v.strip() for v in value.split(",") if v.strip()]
        elif key == "alwaysapply":
            frontmatter["alwaysApply"] = value.lower() in ("true", "1", "yes", "on")
        else:
            frontmatter[key] = value

    return frontmatter, body


def _load_skill_file(path: Path) -> Optional[Tuple[str, Dict[str, Any], str]]:
    """
    Loads a single .md file. Returns (skill_name, frontmatter, body) or None.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except Exception as e:
        _get_logger().warning("Failed to read %s: %s", path, e)
        return None

    frontmatter, body = _parse_frontmatter(content)
    skill_name = path.stem
    return (skill_name, frontmatter, body)


def load_all_skills(agent_dir: Optional[Path] = None) -> Dict[str, Any]:
    """
    Scans rules/*.md and skills/*.md, parses frontmatter, builds SKILL_MAP and SKILL_TO_TOOLS.
    Returns dict with keys: skill_map, skill_to_tools, always_apply_rules, contents.
    """
    if agent_dir is None:
        agent_dir = Path(__file__).resolve().parent

    rules_dir = agent_dir / "rules"
    skills_dir = agent_dir / "skills"

    skill_map: Dict[str, Dict[str, List[str]]] = {}
    skill_to_tools: Dict[str, List[str]] = {}
    always_apply_rules: List[str] = []
    contents: Dict[str, str] = {}

    for base_dir, prefix in [(rules_dir, "rules"), (skills_dir, "skills")]:
        if not base_dir.exists():
            continue
        for path in sorted(base_dir.glob("*.md")):
            result = _load_skill_file(path)
            if result is None:
                continue
            name, meta, body = result
            full_name = f"{prefix}/{name}" if prefix == "rules" else name

            contents[full_name] = body
            if prefix == "rules":
                contents[name] = body

            if meta.get("alwaysApply"):
                always_apply_rules.append(name)

            keywords = meta.get("keywords", [])
            tools = meta.get("tools", [])
            if isinstance(tools, str):
                tools = [t.strip() for t in tools.split(",") if t.strip()]

            if keywords or tools:
                skill_map[name] = {"keywords": keywords, "tools": tools}
                skill_to_tools[name] = tools

    return {
        "skill_map": skill_map,
        "skill_to_tools": skill_to_tools,
        "always_apply_rules": always_apply_rules,
        "contents": contents,
    }


def _get_cached() -> Dict[str, Any]:
    if not hasattr(_get_cached, "_cache"):
        _get_cached._cache = load_all_skills()
    return _get_cached._cache


def get_skill_map() -> Dict[str, Dict[str, List[str]]]:
    return _get_cached()["skill_map"]


def get_skill_to_tools() -> Dict[str, List[str]]:
    return _get_cached()["skill_to_tools"]


def get_always_apply_rules() -> List[str]:
    return _get_cached()["always_apply_rules"]


def get_skill_content(skill_name: str, prefix: str = "skills") -> Optional[str]:
    """
    Returns the body (without frontmatter) of a skill or rule.
    skill_name: e.g. 'base' for rules/base.md, 'ssma' for skills/ssma.md
    """
    cache = _get_cached()
    contents = cache["contents"]
    if skill_name in contents:
        return contents[skill_name]
    key = f"{prefix}/{skill_name}"
    return contents.get(key)


def get_general_keywords() -> List[str]:
    """
    Returns keywords for the 'general' skill (used when no domain matches).
    """
    skill_map = get_skill_map()
    general = skill_map.get("general", {})
    return general.get("keywords", [])


def reload() -> None:
    """Clears cache. Call after adding/editing skill files."""
    if hasattr(_get_cached, "_cache"):
        del _get_cached._cache
