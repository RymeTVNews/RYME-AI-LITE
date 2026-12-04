"""Serveur local : http://127.0.0.1:8000"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import orchestrator, commands, attachments, config
from .session import Session

app = FastAPI(title=config.NAME)
SESSIONS: dict[str, Session] = {}
app.mount("/files", StaticFiles(directory=str(config.WORKSPACE)), name="files")


class FileIn(BaseModel):
    name: str
    data: str   # contenu en base64


class Msg(BaseModel):
    message: str = ""
    files: list[FileIn] = []
    session_id: str = "default"
    auto_edits: bool | None = None


class Approve(BaseModel):
    session_id: str = "default"
    approve: bool = False


class Reset(BaseModel):
    session_id: str = "default"


def _sess(sid: str) -> Session:
    return SESSIONS.setdefault(sid, Session())


def _pack(s: Session, out: dict) -> dict:
    out.setdefault("images", [])
    out["root"] = str(s.root)
    out["tasks"] = s.tasks
    out["auto_edits"] = s.auto_edits
    return out


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"name": config.NAME, "model": config.MODEL}


@app.post("/chat")
def chat(m: Msg):
    s = _sess(m.session_id)
    if m.auto_edits is not None:
        s.auto_edits = m.auto_edits
    text = m.message.strip()
    if text.startswith("/") and not m.files:
        out = commands.handle(s, text)
        if out is not None:
            return _pack(s, out)
    if m.files:
        text = attachments.build_message(s, [f.model_dump() for f in m.files], text)
    return _pack(s, orchestrator.run(s, text))


@app.post("/approve")
def approve(a: Approve):
    s = _sess(a.session_id)
    return _pack(s, orchestrator.resume(s, a.approve))


@app.post("/reset")
def reset(r: Reset):
    s = _sess(r.session_id)
    s.reset()
    return {"ok": True}
