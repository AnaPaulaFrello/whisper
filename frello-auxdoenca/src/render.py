import re
from typing import Any, Dict


def deep_get(d: Dict[str, Any], path: str):
    cur = d
    for part in path.split("."):
        if cur is None:
            return None
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def render_template(md: str, data: Dict[str, Any]) -> str:
    def repl(m):
        key = m.group(1).strip()
        val = deep_get(data, key)
        if val is None:
            return "não localizado"
        return str(val)

    return re.sub(r"\{\{([^}]+)\}\}", repl, md)
