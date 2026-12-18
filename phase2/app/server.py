"""Offline FastAPI server reusing the Phase 1 UI. Run from phase2/:  uvicorn app.server:app --reload"""
import sys, time, uuid
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.chatbot import respond  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
app = FastAPI(title="PyMentor Phase 2 (rule-based, offline)")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")
SESS: dict = {}

class Chat(BaseModel):
    message: str
    session_id: Optional[str] = None
    force_mock: Optional[bool] = False

@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

@app.post("/api/chat")
def chat(p: Chat):
    msg = p.message.strip()
    if not msg:
        raise HTTPException(400, "Message cannot be empty.")
    sid = p.session_id or str(uuid.uuid4())
    t0 = time.perf_counter()
    r = respond(sid, msg)
    return {"session_id": sid, "response": r["response"],
            "response_time_ms": round((time.perf_counter() - t0) * 1000, 2),
            "tokens_used": 0, "status": r.get("status", "success"),
            "model_used": "rule-based-engine"}

@app.post("/api/session/reset")
def reset(p: dict):
    from app.chatbot import SESSIONS
    SESSIONS.pop(p.get("session_id", ""), None)
    return {"status": "success"}

# Phase 1 UI drawers call these; stubs keep the UI from erroring.
@app.get("/api/logs")
def logs(limit: int = 50, offset: int = 0, session_id: Optional[str] = None):
    return {"logs": [], "count": 0}

@app.get("/api/logs/analytics")
def analytics():
    return {"total_queries": 0, "avg_response_time_ms": 0}
