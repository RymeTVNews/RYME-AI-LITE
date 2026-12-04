"""Serveur local : http://127.0.0.1:8000"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import orchestrator, config, attachments

app = FastAPI(title=config.NAME)
SESSIONS: dict[str, list] = {}
app.mount("/files", StaticFiles(directory=str(config.WORKSPACE)), name="files")


class FileIn(BaseModel):
    name: str
    content: str


class Msg(BaseModel):
    message: str = ""
    files: list[FileIn] = []
    session_id: str = "default"
    allow_code: bool = False


class Reset(BaseModel):
    session_id: str = "default"


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"name": config.NAME, "model": config.MODEL}


@app.post("/chat")
def chat(m: Msg):
    hist = SESSIONS.setdefault(m.session_id, orchestrator.new_session())
    text = attachments.build_message([f.model_dump() for f in m.files], m.message)
    return orchestrator.run(hist, text, m.allow_code)


@app.post("/reset")
def reset(r: Reset):
    SESSIONS.pop(r.session_id, None)
    return {"ok": True}
