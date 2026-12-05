"""Outils de RYME AI. Chaque outil reçoit la session (s) et renvoie du texte.
Niveaux d'autorisation : never = libre, edit = demande sauf mode auto, always = demande toujours."""
import fnmatch
import ipaddress
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlparse
import httpx
from . import config, comfy, extract

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".idea", ".vscode", "ComfyUI_windows_portable", "uploads_ryme"}


def _safe(s, rel):
    root = s.root.resolve()
    p = (root / (rel or ".")).resolve()
    if p != root and root not in p.parents:
        raise ValueError("Chemin hors du dossier de travail : interdit.")
    return p


def _is_text(p) -> bool:
    try:
        with open(p, "rb") as f:
            return extract.looks_text(f.read(4096))
    except OSError:
        return False


def _walk(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            yield os.path.join(d, f)


def _track(s, p, action):
    rel = os.path.relpath(p, s.root.resolve()).replace("\\", "/")
    s.artifacts = [a for a in s.artifacts if a["path"] != rel] + [{"path": rel, "action": action}]


def list_files(s, path="."):
    p = _safe(s, path)
    if not p.exists():
        return "Introuvable."
    return "\n".join(sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())) or "(vide)"


def read_file(s, path, start_line=1, max_lines=200):
    p = _safe(s, path)
    if not p.is_file():
        return "Fichier introuvable."
    if not _is_text(p):
        return "Fichier non texte (importez-le avec le bouton 📎 pour en extraire le contenu)."
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    a = max(int(start_line) - 1, 0)
    b = a + max(int(max_lines), 1)
    out = "\n".join(f"{i + 1}: {l}" for i, l in enumerate(lines[a:b], a))
    if b < len(lines):
        out += f"\n[... {len(lines) - b} lignes suivantes : relire avec start_line={b + 1}]"
    return out or "(fichier vide)"


def write_file(s, path, content):
    p = _safe(s, path)
    existed = p.exists()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    _track(s, p, "modifié" if existed else "créé")
    return f"Écrit {len(content)} caractères dans {path}."


def edit_file(s, path, old, new):
    p = _safe(s, path)
    if not p.is_file():
        return "Fichier introuvable."
    text = p.read_text(encoding="utf-8", errors="replace")
    n = text.count(old)
    if n == 0:
        return "Texte à remplacer introuvable : relisez le fichier et copiez le texte exact."
    if n > 1:
        return f"Le texte apparaît {n} fois : donnez plus de contexte pour qu'il soit unique."
    p.write_text(text.replace(old, new, 1), encoding="utf-8")
    _track(s, p, "modifié")
    return f"Modifié : {path}"


def find_files(s, pattern="*"):
    root = s.root.resolve()
    res = []
    for f in _walk(root):
        rel = os.path.relpath(f, root).replace("\\", "/")
        if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(os.path.basename(rel), pattern):
            res.append(rel)
            if len(res) >= 100:
                res.append("[... liste tronquée à 100]")
                break
    return "\n".join(res) or "Aucun fichier."


def search_text(s, query, path=".", file_pattern="*"):
    base = _safe(s, path)
    try:
        rx = re.compile(query, re.I)
    except re.error:
        rx = re.compile(re.escape(query), re.I)
    root = s.root.resolve()
    files = [str(base)] if base.is_file() else _walk(base)
    res = []
    for f in files:
        if not fnmatch.fnmatch(os.path.basename(f), file_pattern):
            continue
        try:
            if os.path.getsize(f) > 1_000_000 or not _is_text(f):
                continue
            for i, line in enumerate(open(f, encoding="utf-8", errors="replace"), 1):
                if rx.search(line):
                    res.append(f"{os.path.relpath(f, root).replace(chr(92), '/')}:{i}: {line.strip()[:200]}")
                    if len(res) >= 50:
                        return "\n".join(res) + "\n[... résultats tronqués à 50]"
        except OSError:
            continue
    return "\n".join(res) or "Aucun résultat."


def _decode(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp850", errors="replace")


def _run(cmd, s, shell):
    try:
        r = subprocess.run(cmd, shell=shell, cwd=str(s.root), capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "Délai dépassé (60 s)."
    out = _decode(r.stdout) + _decode(r.stderr)
    return (out.strip() or "(aucune sortie)") + f"\n[code de sortie : {r.returncode}]"


def run_command(s, command):
    return _run(command, s, True)


def run_python(s, code):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "run.py")
        open(f, "w", encoding="utf-8").write(code)
        return _run([sys.executable, "-I", f], s, False)


def web_search(s, query):
    try:
        from ddgs import DDGS
        res = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"Recherche indisponible : {e}"
    return "\n\n".join(f"{x.get('title')}\n{x.get('href')}\n{x.get('body', '')}" for x in res) or "Aucun résultat."


def _private_host(host: str) -> bool:
    if host in ("localhost", "") or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


def web_fetch(s, url):
    u = urlparse(url)
    if u.scheme not in ("http", "https") or _private_host(u.hostname or ""):
        return "URL refusée (seules les adresses web publiques http/https sont permises)."
    try:
        r = httpx.get(url, timeout=20, follow_redirects=True, headers={"User-Agent": "RYME-AI"})
    except Exception as e:
        return f"Page inaccessible : {e}"
    ctype = r.headers.get("content-type", "") if hasattr(r, "headers") else ""
    text = extract.html_to_text(r.text) if "html" in ctype or r.text.lstrip().startswith("<") else r.text
    return text[:6000] or "(page vide)"


def update_tasks(s, tasks):
    s.tasks = str(tasks)[:1500]
    return "Liste de tâches mise à jour."


def generate_image(s, prompt):
    return comfy.generate(prompt)


def list_dir(s, path="."):
    """Liste détaillée d'un dossier : nom, type, taille."""
    p = _safe(s, path)
    if not p.exists():
        return "Introuvable."
    if not p.is_dir():
        return "Ce n'est pas un dossier."
    root = s.root.resolve()
    rows = []
    for x in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        if x.name in SKIP_DIRS:
            continue
        rel = os.path.relpath(x, root).replace("\\", "/")
        if x.is_dir():
            rows.append(f"📁 {rel}/")
        else:
            rows.append(f"📄 {rel}  ({x.stat().st_size} octets)")
    return "\n".join(rows) or "(vide)"


def get_file_info(s, path):
    p = _safe(s, path)
    if not p.exists():
        return "Introuvable."
    root = s.root.resolve()
    rel = os.path.relpath(p, root).replace("\\", "/")
    st = p.stat()
    ext = p.suffix.lower()
    if p.is_dir():
        nfiles = sum(1 for _ in _walk(p))
        return f"Dossier : {rel}\nTaille totale : {sum(os.path.getsize(f) for f in _walk(p))} octets\nFichiers : {nfiles}"
    kind = "texte" if _is_text(p) else "binaire"
    if ext in (".py",):
        kind += " (Python)"
    elif ext in (".md", ".txt"):
        kind += " (texte)"
    elif ext in (".html", ".htm"):
        kind += " (HTML)"
    elif ext in (".json",):
        kind += " (JSON)"
    elif ext in (".csv",):
        kind += " (CSV)"
    return (f"Fichier : {rel}\nType : {kind}\nExtension : {ext or '(aucune)'}\n"
            f"Taille : {st.st_size} octets\nModifié : {st.st_mtime}")


def move_file(s, from_path, to_path):
    src_p = _safe(s, from_path)
    dst_p = _safe(s, to_path)
    if not src_p.is_file():
        return "Fichier source introuvable."
    if dst_p.exists():
        return "La destination existe déjà."
    src_p.rename(dst_p)
    _track(s, dst_p, "déplacé")
    rel = os.path.relpath(src_p, s.root.resolve()).replace("\\", "/")
    rel2 = os.path.relpath(dst_p, s.root.resolve()).replace("\\", "/")
    return f"Déplacé : {rel} → {rel2}"


def copy_file(s, from_path, to_path):
    import shutil
    src_p = _safe(s, from_path)
    dst_p = _safe(s, to_path)
    if not src_p.is_file():
        return "Fichier source introuvable."
    if dst_p.exists():
        return "La destination existe déjà."
    shutil.copy2(src_p, dst_p)
    _track(s, dst_p, "copié")
    rel2 = os.path.relpath(dst_p, s.root.resolve()).replace("\\", "/")
    return f"Copié dans : {rel2}"


def delete_file(s, path):
    p = _safe(s, path)
    if not p.exists():
        return "Fichier introuvable."
    if p.is_dir():
        return "Utilisez run_command pour supprimer un dossier (rimraf / rmdir)."
    p.unlink()
    _track(s, p, "supprimé")
    rel = os.path.relpath(p, s.root.resolve()).replace("\\", "/")
    return f"Supprimé : {rel}"


def create_dir(s, path):
    p = _safe(s, path)
    if p.exists():
        return "Ce dossier existe déjà."
    p.mkdir(parents=True, exist_ok=True)
    rel = os.path.relpath(p, s.root.resolve()).replace("\\", "/")
    return f"Dossier créé : {rel}"


def append_file(s, path, content):
    p = _safe(s, path)
    existed = p.exists()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(content)
    _track(s, p, "modifié" if existed else "créé")
    return f"Ajouté {len(content)} caractères à {path}."


_GIT_READONLY = {"status", "diff", "log", "show", "branch", "ls-files", "ls-tree",
                 "stash", "tag", "remote", "config", "shortlog", "reflog", "blame"}


def run_git(s, args):
    """Exécute une commande Git en lecture seule (status, diff, log, etc.)."""
    parts = str(args).strip().split()
    if not parts:
        return "Usage : run_git « status » / « diff » / « log --oneline -10 » …"
    cmd = parts[0]
    if cmd not in _GIT_READONLY:
        return f"Commande Git interdite : '{cmd}'. Seules les commandes en lecture seule sont permises : {', '.join(sorted(_GIT_READONLY))}."
    return _run(["git"] + parts, s, False)


def list_ollama_models(s):
    try:
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=10)
        models = r.json().get("models", [])
        if not models:
            return "Aucun modèle installé dans Ollama."
        return "\n".join(f"• {m.get('name', '?')}" + (f"  ({m.get('size', 0) // 1_000_000} Mo)" if m.get('size') else "")
                         for m in models)
    except Exception as e:
        return f"Ollama injoignable : {e}"


def calculate(s, expression):
    """Évalue une expression mathématique de façon sécurisée (pas de code arbitraire)."""
    import ast, math, operator
    expr = str(expression).strip()
    if not expr:
        return "Expression vide."
    expr = expr.replace("^", "**")
    allowed_ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
                   ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
                   ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
    allowed_funcs = {name: getattr(math, name) for name in
                     ("sqrt", "sin", "cos", "tan", "log", "log2", "log10", "exp", "floor", "ceil",
                      "pi", "e", "fabs", "asin", "acos", "atan")}
    node = ast.parse(expr, mode="eval")
    def _eval(n):
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant):
            if isinstance(n.value, (int, float)):
                return n.value
            raise ValueError(f"Constante non numérique : {n.value!r}")
        if isinstance(n, ast.BinOp):
            op = allowed_ops.get(type(n.op))
            if not op:
                raise ValueError(f"Opérateur non autorisé : {type(n.op).__name__}")
            return op(_eval(n.left), _eval(n.right))
        if isinstance(n, ast.UnaryOp):
            op = allowed_ops.get(type(n.op))
            if not op:
                raise ValueError(f"Opérateur non autorisé : {type(n.op).__name__}")
            return op(_eval(n.operand))
        if isinstance(n, ast.Name):
            if n.id in allowed_funcs:
                return allowed_funcs[n.id]
            raise ValueError(f"Nom non autorisé : {n.id}")
        if isinstance(n, ast.Call):
            if not isinstance(n.func, ast.Name) or n.func.id not in allowed_funcs:
                raise ValueError("Fonction non autorisée.")
            return allowed_funcs[n.func.id](*[_eval(a) for a in n.args])
        raise ValueError(f"Nœud AST non autorisé : {type(n).__name__}")
    result = _eval(node)
    return f"{expr} = {result}"


def read_image_file(s, path):
    """Décrit une image du dossier de travail avec le modèle de vision Ollama."""
    p = _safe(s, path)
    if not p.is_file():
        return "Fichier introuvable."
    from . import vision
    try:
        data = p.read_bytes()
    except OSError as e:
        return f"Image inexploitable : {e}"
    return vision.describe(data)


def project_stats(s):
    """Statistiques du projet : nombre de fichiers, lignes, types."""
    root = s.root.resolve()
    files = list(_walk(root))
    total_size = sum(os.path.getsize(f) for f in files if os.path.isfile(f))
    by_ext = {}
    total_lines = 0
    text_count = 0
    for f in files:
        try:
            ext = os.path.splitext(f)[1].lower() or "(aucune)"
            by_ext[ext] = by_ext.get(ext, 0) + 1
            if _is_text(f):
                text_count += 1
                with open(f, encoding="utf-8", errors="replace") as fh:
                    total_lines += sum(1 for _ in fh)
        except OSError:
            continue
    ext_lines = ", ".join(f"{e}: {n}" for e, n in sorted(by_ext.items(), key=lambda x: -x[1])[:10])
    return (f"Projet : {len(files)} fichiers, {total_size / 1_000:.0f} Ko au total\n"
            f"Fichiers texte : {text_count} ({total_lines} lignes)\n"
            f"Répartition par extension : {ext_lines}")


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}


S = {"type": "string"}
I = {"type": "integer"}
REGISTRY = {
    "list_files": (list_files, "never", _fn("list_files", "Liste les fichiers d'un dossier du projet.", {"path": S}, [])),
    "read_file": (read_file, "never", _fn("read_file", "Lit un fichier texte avec numéros de ligne.", {"path": S, "start_line": I, "max_lines": I}, ["path"])),
    "find_files": (find_files, "never", _fn("find_files", "Cherche des fichiers par motif (ex: *.py).", {"pattern": S}, ["pattern"])),
    "search_text": (search_text, "never", _fn("search_text", "Cherche un texte dans les fichiers du projet (comme grep).", {"query": S, "path": S, "file_pattern": S}, ["query"])),
    "write_file": (write_file, "edit", _fn("write_file", "Crée ou remplace un fichier.", {"path": S, "content": S}, ["path", "content"])),
    "edit_file": (edit_file, "edit", _fn("edit_file", "Remplace un texte exact et unique dans un fichier.", {"path": S, "old": S, "new": S}, ["path", "old", "new"])),
    "run_command": (run_command, "always", _fn("run_command", "Exécute une commande Windows (cmd) dans le dossier du projet.", {"command": S}, ["command"])),
    "run_python": (run_python, "always", _fn("run_python", "Exécute du code Python et renvoie la sortie.", {"code": S}, ["code"])),
    "web_search": (web_search, "never", _fn("web_search", "Recherche sur le web.", {"query": S}, ["query"])),
    "web_fetch": (web_fetch, "never", _fn("web_fetch", "Lit le texte d'une page web (URL publique).", {"url": S}, ["url"])),
    "update_tasks": (update_tasks, "never", _fn("update_tasks", "Note la liste des tâches (une par ligne, [ ] à faire, [x] fait).", {"tasks": S}, ["tasks"])),
    "generate_image": (generate_image, "never", _fn("generate_image", "Génère une image (description détaillée en anglais).", {"prompt": S}, ["prompt"])),
    "list_dir": (list_dir, "never", _fn("list_dir", "Liste détaillée d'un dossier (nom, type, taille).", {"path": S}, [])),
    "get_file_info": (get_file_info, "never", _fn("get_file_info", "Informations sur un fichier ou dossier (taille, type, date).", {"path": S}, ["path"])),
    "move_file": (move_file, "edit", _fn("move_file", "Déplace ou renomme un fichier.", {"from_path": S, "to_path": S}, ["from_path", "to_path"])),
    "copy_file": (copy_file, "edit", _fn("copy_file", "Copie un fichier vers un autre chemin.", {"from_path": S, "to_path": S}, ["from_path", "to_path"])),
    "delete_file": (delete_file, "always", _fn("delete_file", "Supprime définitivement un fichier.", {"path": S}, ["path"])),
    "create_dir": (create_dir, "edit", _fn("create_dir", "Crée un nouveau dossier.", {"path": S}, ["path"])),
    "append_file": (append_file, "edit", _fn("append_file", "Ajoute du texte à la fin d'un fichier (création si absent).", {"path": S, "content": S}, ["path", "content"])),
    "run_git": (run_git, "never", _fn("run_git", "Exécute une commande Git en lecture seule (status, diff, log, show, branch…).", {"args": S}, ["args"])),
    "list_ollama_models": (list_ollama_models, "never", _fn("list_ollama_models", "Liste les modèles installés dans Ollama.", {}, [])),
    "calculate": (calculate, "never", _fn("calculate", "Évalue une expression mathématique (√, sin, cos, log, +, -, *, /, ^…).", {"expression": S}, ["expression"])),
    "read_image_file": (read_image_file, "never", _fn("read_image_file", "Décrit une image du projet avec le modèle de vision (si installé).", {"path": S}, ["path"])),
    "project_stats": (project_stats, "never", _fn("project_stats", "Statistiques du projet : fichiers, tailles, lignes, extensions.", {}, [])),
}

def _tool_enabled(name: str) -> bool:
    """En ligne, run_command/run_python sont désactivés (risque) sauf si RYME_ONLINE_TOOLS=1."""
    if config.LITE and name == "generate_image":
        return False
    if config.ONLINE and not config.ONLINE_TOOLS and name in ("run_command", "run_python"):
        return False
    return True


def active_schemas() -> list:
    return [v[2] for k, v in REGISTRY.items() if _tool_enabled(k)]


def needs_approval(name: str, s) -> bool:
    level = REGISTRY.get(name, (None, "always"))[1]
    return level == "always" or (level == "edit" and not s.auto_edits)


def describe_call(name: str, args: dict) -> dict:
    a = args or {}
    if name == "run_command":
        txt = a.get("command", "")
    elif name == "run_python":
        txt = a.get("code", "")
    elif name == "write_file":
        txt = f"{a.get('path')}\n{str(a.get('content', ''))[:400]}"
    elif name == "edit_file":
        txt = f"{a.get('path')}\n- {str(a.get('old', ''))[:200]}\n+ {str(a.get('new', ''))[:200]}"
    elif name == "append_file":
        txt = f"{a.get('path')}\n+ {str(a.get('content', ''))[:300]}"
    elif name == "move_file":
        txt = f"{a.get('from_path')}  →  {a.get('to_path')}"
    elif name == "copy_file":
        txt = f"{a.get('from_path')}  →  {a.get('to_path')}"
    elif name == "delete_file":
        txt = f"Suppression définitive : {a.get('path')}"
    elif name == "create_dir":
        txt = f"Création du dossier : {a.get('path')}"
    else:
        txt = ", ".join(f"{k}={str(v)[:80]}" for k, v in a.items())
    return {"tool": name, "text": txt[:600]}


def call_tool(s, name: str, args) -> str:
    entry = REGISTRY.get(name)
    if not entry or not _tool_enabled(name):
        return f"Outil indisponible : {name}"
    if not isinstance(args, dict):
        args = {}
    try:
        out = str(entry[0](s, **args))
    except TypeError as e:
        return f"Arguments invalides pour {name} : {e}"
    except Exception as e:
        return f"Erreur de l'outil {name} : {e}"
    if len(out) > config.MAX_TOOL_CHARS and not out.startswith("IMAGE_URL:"):
        out = out[:config.MAX_TOOL_CHARS] + "\n[... résultat tronqué]"
    return out
