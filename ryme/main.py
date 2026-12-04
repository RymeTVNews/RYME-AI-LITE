"""Serveur local : http://127.0.0.1:8000"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import orchestrator, config

app = FastAPI(title=config.NAME)
SESSIONS: dict[str, list] = {}
app.mount("/files", StaticFiles(directory=str(config.WORKSPACE)), name="files")


class Msg(BaseModel):
    message: str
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
    return orchestrator.run(hist, m.message, m.allow_code)


@app.post("/reset")
def reset(r: Reset):
    SESSIONS.pop(r.session_id, None)
    return {"ok": True}
