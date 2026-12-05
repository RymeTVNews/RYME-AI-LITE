"""Commandes commençant par / (comme dans Claude Code)."""
import time
from pathlib import Path
from . import config, orchestrator, plugins, perms, tools, doctor, persistence

AIDE = """Commandes disponibles :
/aide : cette liste
/dossier : affiche le dossier de travail ; /dossier C:\\chemin\\vers\\projet le change
/init : crée un fichier RYME.md (instructions du projet) dans le dossier de travail
/mode auto | demander : modifier les fichiers sans demander, ou demander avant (par défaut)
/web on|off : recherche web automatique avant chaque réponse (activée par défaut)
/rapide : conversation rapide (petit modèle, sans outils) ; /agent : toujours avec les outils ; /auto : choix automatique (par défaut)
/taches : affiche la liste des tâches en cours
/compact : résume la conversation pour libérer de la mémoire (l'auto-compact se fait aussi tout seul)
/stats : état de la conversation (mémoire utilisée, outils, réglages)
/doctor : vérifie l'installation (Ollama, modèles, ffmpeg, dossier, recherche web)
/permissions : règles par outil (autoriser, refuser, demander) ; /permissions autoriser run_command
/reprendre [n] : reprend une conversation enregistrée (elles survivent au redémarrage de RYME)
/nouveau : efface la conversation (l'ancienne est conservée : /reprendre)

{plugins}

Autorisations : écrire ou modifier un fichier demande votre accord (sauf /mode auto) ; lancer une commande ou du Python demande toujours votre accord. Affinez avec /permissions."""

INIT = """# Instructions du projet

- Décrivez ici le projet en 2 ou 3 lignes.
- Langue des réponses : français.
- Règles de code ou habitudes à respecter :
"""

_RULE_LABELS = {"allow": "toujours autoriser", "deny": "toujours refuser", "ask": "toujours demander"}
_VERBS = {"autoriser": "allow", "allow": "allow",
          "refuser": "deny", "deny": "deny",
          "demander": "ask", "ask": "ask",
          "oublier": "", "effacer": "", "reset": "", "default": ""}


def _stats(s) -> str:
    """Rapport /stats : mémoire, outils et réglages de la conversation en cours (inspiré de /stats et du cost-tracker de Claude Code)."""
    budget = config.NUM_CTX * 3
    size = orchestrator._size(s.history)
    pct = min(100, round(size * 100 / budget))
    mins = int((time.time() - s.started) // 60)
    tasks = (s.tasks.splitlines()[0][:60] if s.tasks.splitlines() else "oui") if s.tasks else "non"
    return "\n".join([
        "Statistiques de la conversation (commande /stats)",
        "",
        f"Mémoire : {size} caractères sur {budget} ({pct} %) — résumé automatique à 80 %, /compact à la demande.",
        f"Messages : {len(s.history)} — appels d'outils : {s.tool_calls} — aréfacts : {len(s.artifacts)}.",
        f"Dossier : {s.root}",
        f"Réglages : mode {s.mode} — recherche web {'oui' if s.web else 'non'} — modifications libres {'oui' if s.auto_edits else 'non'} — règles /permissions : {len(perms.all_rules())}.",
        f"Tâches : {tasks} — session : {mins} min.",
    ])


def _permissions(arg: str) -> str:
    """Liste ou change les règles d'autorisation par outil (système de permissions de Claude Code)."""
    parts = arg.split(None, 1)
    if not parts:
        rules = perms.all_rules()
        out = ["Règles d'autorisation par outil (commande /permissions)", ""]
        if rules:
            out.append("Vos règles :")
            out += [f"- {n} : {_RULE_LABELS.get(r, r)}" for n, r in sorted(rules.items())]
        else:
            out.append("Aucune règle personnelle : les défauts s'appliquent.")
        for level, label in (("always", "Toujours demander"), ("edit", "Demander sauf /mode auto"), ("never", "Toujours libre")):
            names = sorted(n for n, e in tools.REGISTRY.items() if e[1] == level)
            out.append(f"{label} : " + ", ".join(names))
        out += ["", "Changer une règle : /permissions autoriser|refuser|demander|oublier <outil>",
                "Exemple : /permissions refuser run_python"]
        return "\n".join(out)
    verb = _VERBS.get(parts[0].lower())
    name = parts[1].strip().lstrip("/").strip() if len(parts) > 1 else ""
    if verb is None or not name:
        return "Usage : /permissions autoriser|refuser|demander|oublier <outil> (ou /permissions pour la liste)."
    if name not in tools.REGISTRY:
        return f"Outil inconnu : {name}. Outils disponibles : " + ", ".join(sorted(tools.REGISTRY))
    perms.set_rule(name, verb)
    if not verb:
        return f"Règle oubliée pour {name} : le défaut s'applique à nouveau."
    return f"Règle enregistrée pour {name} : {_RULE_LABELS[verb]}."


def _reprendre(s, arg: str) -> str:
    """Reprend une conversation enregistrée sur disque (inspiré de /resume de Claude Code)."""
    convs = persistence.list_conversations(exclude=getattr(s, "sid", ""))
    if not convs:
        return "Aucune autre conversation enregistrée à reprendre."
    k = 1
    if arg:
        try:
            k = int(arg)
        except ValueError:
            k = 0
        if k < 1 or k > len(convs):
            return f"Numéro invalide (1 à {len(convs)}). Tapez /reprendre pour voir la liste."
    c = convs[k - 1]
    if not persistence.restore(s, c["id"]):
        return "Conversation enregistrée illisible : reprise impossible."
    when = time.strftime("%d/%m/%Y %H:%M", time.localtime(c["saved_at"]))
    lines = [f"Reprise : {c['messages']} messages du {when}."]
    if len(convs) > 1:
        lines += ["", "Conversations enregistrées :"]
        for i, x in enumerate(convs, 1):
            d = time.strftime("%d/%m/%Y %H:%M", time.localtime(x["saved_at"]))
            lines.append(f"{i}. {d} — {x['messages']} messages" + ("  ← reprise en cours" if i == k else ""))
        lines.append("Choisissez avec /reprendre <numéro>.")
    return "\n".join(lines)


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
        persistence.archive(s)   # l'ancienne conversation reste récupérable avec /reprendre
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
    if cmd == "/web":
        a = arg.lower()
        s.web = (a == "on") if a in ("on", "off") else (not s.web)
        return {"reply": "Recherche web automatique : " + ("activée." if s.web else "désactivée.")}
    if cmd in ("/rapide", "/agent", "/auto"):
        s.mode = cmd[1:]
        return {"reply": {"rapide": "Mode rapide : réponses courtes et rapides, sans outils.",
                          "agent": "Mode agent : tous les outils sont disponibles (plus lent).",
                          "auto": "Mode automatique : rapide pour discuter, agent dès qu'il faut des fichiers, le web ou des commandes."}[s.mode]}
    if cmd == "/taches":
        return {"reply": s.tasks or "Aucune tâche en cours."}
    if cmd == "/compact":
        if len(s.history) < 3:
            return {"reply": "Rien à résumer pour l'instant."}
        try:
            return {"reply": "Conversation résumée :\n" + orchestrator.compact(s)}
        except Exception as e:
            return {"reply": f"Résumé impossible : {e}"}
    if cmd == "/stats":
        return {"reply": _stats(s)}
    if cmd == "/doctor":
        return {"reply": doctor.report(s.root)}
    if cmd == "/permissions":
        return {"reply": _permissions(arg)}
    if cmd == "/reprendre":
        return {"reply": _reprendre(s, arg)}
    if cmd in ("/nouveau", "/clear"):
        persistence.archive(s)   # l'ancienne conversation reste récupérable avec /reprendre
        s.reset()
        return {"reply": "Nouvelle conversation. (La précédente est conservée : /reprendre.)", "clear": True}
    plug = plugins.find_command(cmd)
    if plug:
        return {"prompt": plugins.expand(plug, arg)}
    return None
