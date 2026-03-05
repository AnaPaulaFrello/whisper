import json
import os
from typing import Any, Dict

try:
    import yaml
except Exception:  # pragma: no cover - depende de pacote opcional
    yaml = None


def load_optional_yaml(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {}
    if yaml is None:
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data if isinstance(data, dict) else {}


def deep_merge(base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def parse_json_or_raise(raw: str) -> Dict[str, Any]:
    return json.loads(raw)


def build_valor_causa_rule(config: Dict[str, Any]) -> Dict[str, Any]:
    default = {
        "jurisdicao": "JEF/TRF4",
        "parcelas_vencidas_limite": 12,
        "incluir_12_vincendas": True,
        "observacao": "Estimativa sujeita à confirmação dos salários de contribuição e datas exatas.",
    }
    return deep_merge(default, config)
