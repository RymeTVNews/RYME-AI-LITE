"""Diagnostic de l'installation — commande /doctor (inspirée du /doctor de Claude Code).
Vérifie Ollama, les modèles, ffmpeg, le dossier de travail, la recherche web et l'espace disque."""
import shutil
import time
from pathlib import Path
import httpx
from . import config


def _has(models: set, name: str) -> bool:
    return bool(name) and (name in models or name + ":latest" in models)


def _check_disk(lines: list) -> None:
    try:
        free = shutil.disk_usage(config.WORKSPACE).free
        if free < 2_000_000_000:
            lines.append(f"⚠ Espace disque : seulement {free // 1_000_000_000} Go libres — libérez de la place.")
        else:
            lines.append(f"✔ Espace disque : {free // 1_000_000_000} Go libres.")
    except OSError as e:
        lines.append(f"⚠ Espace disque : mesuration impossible ({e}).")


def _check_workspace(lines: list) -> None:
    w = config.WORKSPACE
    try:
        w.mkdir(parents=True, exist_ok=True)
        probe = w / ".doctor.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        lines.append(f"✔ Dossier de travail : {w}")
    except OSError as e:
        lines.append(f"✖ Dossier de travail inaccessible ({e}) : {w}")


def _check_web(lines: list) -> None:
    try:
        import ddgs  # noqa: F401
        lines.append("✔ Recherche web : prête (DuckDuckGo).")
    except ImportError:
        lines.append("✖ Recherche web : module ddgs absent — réinstallez avec « pip install -r requirements.txt ».")


def _check_models(lines: list, models: set) -> None:
    if _has(models, config.MODEL):
        lines.append(f"✔ Modèle principal : {config.MODEL}.")
    else:
        lines.append(f"✖ Modèle principal absent : {config.MODEL} — tapez « ollama pull {config.MODEL} ».")
    if config.FAST_MODEL != config.MODEL:
        if _has(models, config.FAST_MODEL):
            lines.append(f"✔ Modèle rapide : {config.FAST_MODEL}.")
        else:
            lines.append(f"⚠ Modèle rapide absent : {config.FAST_MODEL} (mode rapide impossible) — « ollama pull {config.FAST_MODEL} ».")
    if config.VISION_MODEL and not _has(models, config.VISION_MODEL):
        lines.append(f"⚠ Modèle de vision absent : {config.VISION_MODEL} (images jointes non décrites) — « ollama pull {config.VISION_MODEL} ».")


def _check_memory(lines: list, root: Path) -> None:
    p = root / "RYME.md"
    if p.is_file():
        try:
            size = len(p.read_text(encoding="utf-8", errors="replace"))
            lines.append(f"✔ Instructions du projet (RYME.md) : {size} caractères dans {root}.")
        except OSError:
            lines.append(f"⚠ Instructions du projet (RYME.md) : présent mais illisible.")
    else:
        lines.append(f"ℹ Aucun RYME.md dans {root} — tapez /init pour en créer un.")


def report(root: Path) -> str:
    """Renvoie le rapport de diagnostic, ligne par ligne."""
    lines = ["Diagnostic de l'installation", ""]
    models = set()
    try:
        t0 = time.time()
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        models = {m.get("name", "") for m in r.json().get("models", [])}
        lines.append(f"✔ Ollama : accessible ({int((time.time() - t0) * 1000)} ms, {len(models)} modèle(s) installé(s)).")
        _check_models(lines, models)
    except Exception as e:
        lines.append(f"✖ Ollama : inaccessible ({str(e)[:120]}) — vérifiez que RYME est bien lancé (LANCER_RYME_AI.bat).")
        lines.append(f"  (URL : {config.OLLAMA_URL})")
    if config.ffmpeg_path():
        lines.append("✔ ffmpeg : trouvé (conversions MP4 possibles).")
    else:
        lines.append("⚠ ffmpeg absent : les vidéos ne seront converties qu'en WebM.")
    _check_workspace(lines)
    _check_memory(lines, root)
    _check_web(lines)
    _check_disk(lines)
    errors = sum(1 for l in lines if l.startswith("✖"))
    warns = sum(1 for l in lines if l.startswith("⚠"))
    lines.append("")
    if not errors and not warns:
        lines.append("Tout est en ordre : RYME est prêt.")
    else:
        lines.append(f"{errors} problème(s), {warns} avertissement(s). Corrigez les lignes ✖ en priorité.")
    return "\n".join(lines)
