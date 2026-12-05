"""Commandes commençant par / (comme dans Claude Code)."""
from pathlib import Path
from . import config, orchestrator, plugins

AIDE = """Commandes disponibles :
/aide : cette liste
/rapide : active ou désactive l'agent de conversation rapide (modèle plus petit, réponses plus rapides)
/dossier : affiche le dossier de travail ; /dossier C:\\chemin\\vers\\projet le change
/init : crée un fichier RYME.md (instructions du projet) dans le dossier de travail
/mode auto | demander : modifier les fichiers sans demander, ou demander avant (par défaut)
/taches : affiche la liste des tâches en cours
/compact : résume la conversation pour libérer de la mémoire
/nouveau : efface la conversation

Agents (menu 🧪 dans l'interface) : recherche web, analyse de données, résumé, traduction, tests,
correction, bilan, message de commit, calcul.
Outils (menu ⚙️ dans l'interface) : calculatrice, statistiques du projet, état Git, modèles Ollama.

Outils du modèle : lire/chercher/créer/modifier des fichiers, déplacer/copier/supprimer,
créer des dossiers, Git en lecture seule, calculs mathématiques, statistiques du projet,
recherche web, planification de tâches.

Autorisations : écrire ou modifier un fichier demande votre accord (sauf /mode auto) ; lancer une commande ou du Python demande toujours votre accord.
RYME répond en français, de façon directe et courte. Les réponses s'affichent mot par mot."""

INIT = """# Instructions du projet

- Décrivez ici le projet en 2 ou 3 lignes.
- Langue des réponses : français.
- Règles de code ou habitudes à respecter :
"""


def handle(s, text: str):
    """Renvoie un dict de réponse si c'est une commande connue, sinon None."""
    parts = text.strip().split(None, 1)
    cmd, arg = parts[0].lower(), (parts[1].strip() if len(parts) > 1 else "")
    if cmd == "/aide":
        lines = [f"/{c['name']} : {c['description']}" for p in plugins.load_all() for c in p["commands"]]
        return {"reply": AIDE.replace("{plugins}", "Commandes des plug-ins :\n" + "\n".join(lines) if lines else "")}
    if cmd == "/dossier":
        if not arg:
            return {"reply": f"Dossier de travail : {s.root}"}
        p = Path(arg.strip('"')).expanduser()
        if not p.is_dir():
            return {"reply": f"Dossier introuvable : {p}"}
        s.root = p.resolve()
        s.reset()
        return {"reply": f"Dossier de travail changé : {s.root}\nLa conversation a été remise à zéro."}
    if cmd == "/init":
        f = s.root / "RYME.md"
        if f.exists():
            return {"reply": f"{f.name} existe déjà dans {s.root}."}
        f.write_text(INIT, encoding="utf-8")
        s.refresh_system()
        return {"reply": f"{f.name} créé dans {s.root}. Ouvrez-le et complétez-le : RYME le lira à chaque conversation."}
    if cmd == "/mode":
        if arg.lower() in ("auto", "demander"):
            s.auto_edits = arg.lower() == "auto"
        return {"reply": "Mode : " + ("modifications de fichiers automatiques" if s.auto_edits else "demander avant de modifier")}
    if cmd == "/rapide":
        if arg.lower() in ("oui", "on", "1", "vrai"):
            s.fast = True
        elif arg.lower() in ("non", "off", "0", "faux"):
            s.fast = False
        else:
            s.fast = not s.fast
        return {"reply": "Agent rapide : " + ("activé (réponses plus rapides)" if s.fast else "désactivé")}
    if cmd == "/taches":
        return {"reply": s.tasks or "Aucune tâche en cours."}
    if cmd == "/compact":
        if len(s.history) < 3:
            return {"reply": "Rien à résumer pour l'instant."}
        try:
            return {"reply": "Conversation résumée :\n" + orchestrator.compact(s)}
        except Exception as e:
            return {"reply": f"Résumé impossible : {e}"}
    if cmd in ("/nouveau", "/clear"):
        s.reset()
        return {"reply": "Nouvelle conversation."}
    plug = plugins.find_command(cmd)
    if plug:
        return {"prompt": plugins.expand(plug, arg)}
    return None
