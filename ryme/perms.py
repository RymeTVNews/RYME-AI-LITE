"""Règles d'autorisation par outil (inspiré du système de permissions de Claude Code).
Trois règles possibles : allow (libre), deny (refusé), ask (toujours demander).
Les règles sont enregistrées dans RYME_workspace/permissions.json et valent pour toutes les conversations."""
import json
from . import config

PATH = config.WORKSPACE / "permissions.json"
_rules = None


def _load() -> dict:
    global _rules
    if _rules is None:
        try:
            data = json.loads(PATH.read_text(encoding="utf-8"))
            _rules = {k: v for k, v in data.items() if v in ("allow", "deny", "ask")} if isinstance(data, dict) else {}
        except (OSError, ValueError):
            _rules = {}
    return _rules


def rule(name: str) -> str:
    """Règle enregistrée pour un outil ("" = défaut)."""
    return _load().get(name, "")


def set_rule(name: str, value: str) -> None:
    """Enregistre (value) ou oublie (value vide) la règle de l'outil, et la sauvegarde."""
    rules = _load()
    if value:
        rules[name] = value
    else:
        rules.pop(name, None)
    try:
        PATH.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def all_rules() -> dict:
    return dict(_load())
