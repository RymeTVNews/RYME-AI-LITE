"""Choix du mode : « rapide » (conversation seule, petit modèle) ou « agent » (outils)."""
import re

_TOOL = re.compile(
    r"(fichier|dossier|r[ée]pertoire|projet|\b[\w-]+\.(py|js|ts|html?|css|json|txt|md|csv|xlsx?|docx?|pdf|pptx?|zip|bat|ps1|sql|java|cpp|go|rs)\b"
    r"|enregistre|sauvegarde|supprime|renomme|modifie|corrige|\blis\b|ouvre|cherche|recherche|trouve"
    r"|\bweb\b|internet|google|\bsite\b|https?://|\blance\b|ex[ée]cute|commande|installe|\bgit\b|t[âa]che"
    r"|dessine|dessin|\bimage\b|vid[ée]o|animation|anim[ée]|\bsvg\b|logo|illustration|affiche|\bscript\b|programme|\bcode\b)", re.I)


def needs_agent(text: str) -> bool:
    return bool(_TOOL.search(text or ""))


def choose(s, text: str, has_files: bool = False, forced_agent: bool = False) -> str:
    if forced_agent or has_files or s.pending:
        return "agent"
    if s.mode in ("rapide", "agent"):
        return s.mode
    return "agent" if needs_agent(text) else "rapide"
