"""Serveur : http://127.0.0.1:8000 en local, http://<adresse>:8000 en ligne (RYME_ONLINE=1)."""
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import orchestrator, commands, attachments, api, config
from .session import Session

app = FastAPI(title=config.NAME)
SESSIONS: dict[str, Session] = {}
INLINE_IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
# En ligne, /files n'est pas monté : les fichiers sont servis uniquement via
# /api/download (authentifié), jamais en direct.
if not config.ONLINE:
    app.mount("/files", StaticFiles(directory=str(config.WORKSPACE)), name="files")


class FileIn(BaseModel):
    name: str
    data: str   # contenu en base64


class Msg(BaseModel):
    message: str = ""
    files: list[FileIn] = []
    session_id: str = "default"
    auto_edits: bool | None = None
    fast: bool | None = None


class Approve(BaseModel):
    session_id: str = "default"
    approve: bool = False
    fast: bool | None = None


class Reset(BaseModel):
    session_id: str = "default"


class NameIn(BaseModel):
    session_id: str = "default"
    name: str = ""


class FastIn(BaseModel):
    session_id: str = "default"
    fast: bool = False


class CalcIn(BaseModel):
    expression: str = ""


class GitIn(BaseModel):
    session_id: str = "default"
    args: str = ""


def _sess(sid: str) -> Session:
    return SESSIONS.setdefault(sid, Session())


def _pack(s: Session, out: dict) -> dict:
    out.setdefault("images", [])
    out["root"] = str(s.root)
    out["tasks"] = s.tasks
    out["auto_edits"] = s.auto_edits
    out["fast"] = s.fast
    out["artifacts"] = len(s.artifacts)
    return out


def _prepare(s: Session, m: Msg):
    """Renvoie (réponse immédiate ou None, texte à donner au modèle)."""
    if m.auto_edits is not None:
        s.auto_edits = m.auto_edits
    if m.fast is not None:
        s.fast = m.fast
    text = m.message.strip()
    if text.startswith("/") and not m.files:
        out = commands.handle(s, text)
        if out is not None:
            if "prompt" in out:
                return None, out["prompt"]
            return out, ""
    if m.files:
        text = attachments.build_message(s, [f.model_dump() for f in m.files], text)
    return None, text


def _stream(s: Session, gen):
    def it():
        try:
            for ev in gen:
                if ev.get("type") == "done":
                    _pack(s, ev)
                yield json.dumps(ev, ensure_ascii=False) + "\n"
        except Exception as e:  # ne jamais laisser le navigateur sans réponse
            yield json.dumps(_pack(s, {"type": "done", "reply": f"Erreur interne : {e}", "streamed": False}), ensure_ascii=False) + "\n"
    return StreamingResponse(it(), media_type="application/x-ndjson")


def _guard(fn):
    try:
        return fn()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.middleware("http")
async def _auth_mw(request: Request, call_next):
    """En mode en ligne, exige le token sur toutes les routes sauf / et /health."""
    if config.ONLINE and config.TOKEN and request.url.path not in ("/", "/health"):
        tok = (request.headers.get("X-RYME-Token")
               or request.headers.get("Authorization", "").removeprefix("Bearer ").strip())
        if tok != config.TOKEN:
            return JSONResponse({"detail": "Token manquant ou invalide."}, status_code=401)
    return await call_next(request)


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"name": config.NAME, "model": config.MODEL, "online": config.ONLINE}


@app.post("/chat")
def chat(m: Msg):
    s = _sess(m.session_id)
    imm, text = _prepare(s, m)
    return _pack(s, imm if imm is not None else orchestrator.run(s, text))


@app.post("/chat/stream")
def chat_stream(m: Msg):
    s = _sess(m.session_id)
    imm, text = _prepare(s, m)
    gen = iter([dict(imm, type="done", streamed=False)]) if imm is not None else orchestrator.run_stream(s, text)
    return _stream(s, gen)


@app.post("/approve")
def approve(a: Approve):
    s = _sess(a.session_id)
    if a.fast is not None:
        s.fast = a.fast
    return _pack(s, orchestrator.resume(s, a.approve))


@app.post("/approve/stream")
def approve_stream(a: Approve):
    s = _sess(a.session_id)
    if a.fast is not None:
        s.fast = a.fast
    return _stream(s, orchestrator.resume_stream(s, a.approve))


@app.post("/reset")
def reset(r: Reset):
    _sess(r.session_id).reset()
    return {"ok": True}


# ---- menu latéral ----
@app.get("/api/tree")
def api_tree(session_id: str = "default", path: str = "."):
    return _guard(lambda: api.tree(_sess(session_id), path))


@app.get("/api/file")
def api_file(session_id: str = "default", path: str = ""):
    return _guard(lambda: api.read(_sess(session_id), path))


@app.get("/api/download")
def api_download(session_id: str = "default", path: str = ""):
    p = _guard(lambda: api.resolve(_sess(session_id), path))
    if not p.is_file():
        raise HTTPException(status_code=404, detail="Fichier introuvable.")
    headers = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"}
    if p.suffix.lower() in INLINE_IMAGES:
        return FileResponse(p, headers=headers)
    return FileResponse(p, filename=p.name, headers=headers)   # téléchargement, jamais affiché dans la page


@app.get("/api/search")
def api_search(session_id: str = "default", q: str = "", scope: str = "project"):
    if scope == "web":
        return {"results": _guard(lambda: api.search_web(q))}
    return {"results": api.search_project(_sess(session_id), q)}


@app.get("/api/artifacts")
def api_artifacts(session_id: str = "default"):
    return {"items": api.artifacts(_sess(session_id))}


@app.get("/api/plugins")
def api_plugins():
    return api.plugin_list()


@app.post("/api/newproject")
def api_newproject(n: NameIn):
    return _pack(_sess(n.session_id), _guard(lambda: api.new_project(_sess(n.session_id), n.name)))


@app.post("/api/newfile")
def api_newfile(n: NameIn):
    return _guard(lambda: api.new_file(_sess(n.session_id), n.name))


@app.post("/api/newplugin")
def api_newplugin():
    return api.new_plugin()


@app.post("/api/fast")
def api_fast(f: FastIn):
    """Active/désactive l'agent de conversation rapide (sans lancer le modèle)."""
    s = _sess(f.session_id)
    s.fast = f.fast
    return _pack(s, {"message": "Agent rapide : " + ("activé (réponses plus rapides)" if s.fast else "désactivé")})


# ---- outils système (boutons de l'interface) ----
@app.post("/api/calculate")
def api_calculate(c: CalcIn):
    """Calcule une expression mathématique de façon sécurisée."""
    from . import tools as _tools
    return {"result": _tools.call_tool(_sess("default"), "calculate", {"expression": c.expression})}


@app.post("/api/stats")
def api_stats(session_id: str = "default"):
    """Statistiques du projet."""
    from . import tools as _tools
    return {"result": _tools.call_tool(_sess(session_id), "project_stats", {})}


@app.post("/api/git")
def api_git(g: GitIn):
    """Commande Git en lecture seule (status, diff, log…)."""
    from . import tools as _tools
    return {"result": _tools.call_tool(_sess(g.session_id), "run_git", {"args": g.args})}


@app.get("/api/models")
def api_models():
    """Modèles Ollama installés."""
    from . import tools as _tools
    return {"result": _tools.call_tool(_sess("default"), "list_ollama_models", {})}
