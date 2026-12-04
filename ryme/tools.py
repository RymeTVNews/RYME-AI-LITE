"""Outils de RYME AI. Chaque outil renvoie du texte."""
import shutil
import subprocess
import sys
from . import config, comfy


def _safe_path(rel: str):
    p = (config.WORKSPACE / rel).resolve()
    if p != config.WORKSPACE and config.WORKSPACE not in p.parents:
        raise ValueError("Chemin hors de l'espace de travail interdit.")
    return p


def list_files(path: str = ".") -> str:
    p = _safe_path(path)
    if not p.exists():
        return "Introuvable."
    return "\n".join(sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())) or "(vide)"


def read_file(path: str) -> str:
    return _safe_path(path).read_text(encoding="utf-8", errors="replace")[:20000]


def write_file(path: str, content: str) -> str:
    p = _safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Écrit {len(content)} caractères dans {path}."


def _docker_ok() -> bool:
    if not shutil.which("docker"):
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=8).returncode == 0
    except Exception:
        return False


def run_python(code: str, allow_local: bool = False) -> str:
    sandbox = config.WORKSPACE / ".sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / "run.py").write_text(code, encoding="utf-8")
    if _docker_ok():  # isolé : sans réseau, mémoire limitée
        cmd = ["docker", "run", "--rm", "--network", "none", "--memory", "512m", "--cpus", "1",
               "-v", f"{config.WORKSPACE}:/work", "-w", "/work",
               "python:3.12-slim", "python", ".sandbox/run.py"]
    elif allow_local:  # directement sur le PC, avec l'accord de l'utilisateur
        cmd = [sys.executable, "-I", str(sandbox / "run.py")]
    else:
        return ("Exécution de code désactivée : l'utilisateur doit cocher la case "
                "« Autoriser l'exécution de code Python sur mon PC » dans l'interface.")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=str(config.WORKSPACE))
    except subprocess.TimeoutExpired:
        return "Délai dépassé (60 s)."
    return ((r.stdout or "") + (r.stderr or ""))[:8000] or "(aucune sortie)"


def web_search(query: str) -> str:
    try:
        from ddgs import DDGS
        res = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"Recherche indisponible : {e}"
    return "\n\n".join(f"{x.get('title')}\n{x.get('href')}\n{x.get('body','')}" for x in res) or "Aucun résultat."


def generate_image(prompt: str) -> str:
    return comfy.generate(prompt)


REGISTRY = {"list_files": list_files, "read_file": read_file, "write_file": write_file,
            "run_python": run_python, "web_search": web_search, "generate_image": generate_image}


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}


S = {"type": "string"}
SCHEMAS = [
    _fn("list_files", "Liste les fichiers de l'espace de travail.", {"path": S}, []),
    _fn("read_file", "Lit un fichier texte de l'espace de travail.", {"path": S}, ["path"]),
    _fn("write_file", "Écrit un fichier texte dans l'espace de travail.", {"path": S, "content": S}, ["path", "content"]),
    _fn("run_python", "Exécute du code Python et renvoie la sortie.", {"code": S}, ["code"]),
    _fn("web_search", "Recherche sur le web.", {"query": S}, ["query"]),
    _fn("generate_image", "Génère une image (description détaillée en anglais).", {"prompt": S}, ["prompt"]),
]


def active_schemas() -> list:
    if config.LITE:
        return [s for s in SCHEMAS if s["function"]["name"] != "generate_image"]
    return SCHEMAS


def call_tool(name: str, args: dict, allow_local_code: bool = False) -> str:
    fn = REGISTRY.get(name)
    if config.LITE and name == "generate_image":
        return "Génération d'image indisponible dans la version Lite."
    if not fn:
        return f"Outil inconnu : {name}"
    try:
        if name == "run_python":
            return str(fn(allow_local=allow_local_code, **args))
        return str(fn(**args))
    except Exception as e:
        return f"Erreur de l'outil {name} : {e}"
