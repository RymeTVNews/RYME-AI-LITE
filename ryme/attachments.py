"""Fichiers importés depuis l'interface : copie dans l'espace de travail + texte pour le modèle."""
import re
from pathlib import Path
from . import config

MAX_FILES = 5
MAX_SAVED_CHARS = 300_000


def _safe_name(name: str) -> str:
    base = re.sub(r"[^\w.\- ]", "_", Path(name or "").name).strip(" .")[:100]
    return base or "fichier.txt"


def build_message(files: list[dict], question: str) -> str:
    """Renvoie le message à donner au modèle : fichiers joints + question."""
    if not files:
        return question
    uploads = config.WORKSPACE / "uploads"
    uploads.mkdir(exist_ok=True)
    parts = []
    for f in files[:MAX_FILES]:
        name = _safe_name(f.get("name", ""))
        text = str(f.get("content", ""))[:MAX_SAVED_CHARS]
        (uploads / name).write_text(text, encoding="utf-8")
        shown = text[:config.MAX_FILE_CHARS]
        cut = ", début seulement" if len(text) > len(shown) else ""
        parts.append(f"[Fichier joint : {name}{cut} ; copie complète lisible avec read_file : uploads/{name}]\n"
                     f"```\n{shown}\n```")
    q = question.strip() or "Résume ce contenu."
    return "\n\n".join(parts) + "\n\n" + q
