"""Conversations enregistrées sur disque (inspiré de /resume de Claude Code).
Chaque échange terminé est sauvegardé dans RYME_workspace\\sessions : la conversation
revient au redémarrage du serveur, et /reprendre retrouve les anciennes conversations."""
import json
import re
import time
from pathlib import Path
from . import config

DIR = config.WORKSPACE / "sessions"
_SAFE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _path(sid: str) -> Path | None:
    """Fichier de la conversation, ou None si l'identifiant n'est pas sûr pour un nom de fichier."""
    if not _SAFE.match(sid or ""):
        return None
    return DIR / (sid + ".json")


def save(s) -> None:
    """Écrit l'état de la conversation (appelé après chaque échange terminé). Jamais une erreur fatale."""
    p = _path(getattr(s, "sid", ""))
    if p is None:
        return
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "saved_at": time.time(), "root": str(s.root),
                "auto_edits": s.auto_edits, "web": s.web, "mode": s.mode,
                "tasks": s.tasks, "artifacts": s.artifacts,
                "tool_calls": s.tool_calls, "started": s.started,
                "history": s.history}
        tmp = p.with_name(p.name + ".tmp")   # écriture atomique : jamais de fichier à moitié écrit
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except (OSError, TypeError, ValueError):
        pass


def _apply(s, data: dict) -> bool:
    """Recharge l'état enregistré dans la session. False = enregistrement illisible."""
    hist = data.get("history")
    if not isinstance(hist, list) or not hist or not isinstance(hist[0], dict) or hist[0].get("role") != "system":
        return False
    s.history = hist
    try:
        p = Path(data.get("root") or "") if data.get("root") else None
        s.root = p.resolve() if p and p.is_dir() else config.WORKSPACE
    except (OSError, ValueError):
        s.root = config.WORKSPACE
    s.auto_edits = bool(data.get("auto_edits", False))
    s.web = bool(data.get("web", True))
    s.mode = data.get("mode") if data.get("mode") in ("auto", "rapide", "agent") else "auto"
    s.tasks = str(data.get("tasks") or "")[:1500]
    arts = data.get("artifacts")
    s.artifacts = [a for a in arts if isinstance(a, dict) and a.get("path")][:200] if isinstance(arts, list) else []
    try:
        s.tool_calls = int(data.get("tool_calls") or 0)
        s.started = float(data.get("started") or time.time())
    except (TypeError, ValueError):
        s.tool_calls, s.started = 0, time.time()
    s.pending = None
    if isinstance(s.history[-1], dict) and s.history[-1].get("tool_calls"):   # appel d'outil coupé par un arrêt
        for c in s.history[-1]["tool_calls"]:
            fn = c.get("function") or {} if isinstance(c, dict) else {}
            s.history.append({"role": "tool", "tool_name": fn.get("name", "?"),
                              "content": "Interrompu (redémarrage)."})
    s.refresh_system()
    return True


def load(s, sid: str) -> bool:
    """Recharge la conversation enregistrée pour cet identifiant (False = nouvelle conversation)."""
    p = _path(sid)
    if p is None or not p.is_file():
        return False
    try:
        return _apply(s, json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        return False


def archive(s) -> None:
    """Copie l'enregistrement courant vers un fichier d'archives, avant une remise à zéro
    (/nouveau, /dossier, nouvelle conversation côté serveur)."""
    p = _path(getattr(s, "sid", ""))
    if p is None or not p.is_file():
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        hist = data.get("history")
        if not isinstance(hist, list) or not any(isinstance(m, dict) and m.get("role") == "user" for m in hist):
            return   # rien de parlant à conserver
        dest = p.with_name(f"{p.stem}-{int(time.time())}.json")
        dest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass


def list_conversations(exclude: str = "") -> list:
    """Conversations enregistrées, plus récentes d'abord (hors celle en cours)."""
    out = []
    if not DIR.is_dir():
        return out
    for p in sorted(DIR.glob("*.json")):
        if p.stem == exclude:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            hist = data.get("history")
            if not isinstance(hist, list):
                continue
            n = sum(1 for m in hist if isinstance(m, dict) and m.get("role") in ("user", "assistant") and m.get("content"))
            if n:
                out.append({"id": p.stem, "saved_at": float(data.get("saved_at") or 0),
                            "messages": n, "root": str(data.get("root") or "")})
        except (OSError, ValueError):
            continue
    out.sort(key=lambda c: -c["saved_at"])
    return out


def restore(s, conv_id: str) -> bool:
    """Recharge une conversation enregistrée (autre que la courante) dans la session — /reprendre."""
    p = _path(conv_id)
    if p is None or not p.is_file():
        return False
    try:
        return _apply(s, json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        return False
