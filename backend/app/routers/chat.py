"""Text conversation API (works with no keys) + session state for the live dashboard."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.engine.counsellor import AGENT_NAME, handle_message
from app.engine.memory import SESSIONS, VAPI_INDEX, get_session, new_session
from app.knowledge.catalog import COURSE_BY_ID
from app.tools import registry as T

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

GREETING = (f"Hello! I'm {AGENT_NAME}, the AI admission counsellor for Adamas University. I can help with courses, eligibility, fees, "
            "scholarships, careers, hostel and the admission process. Are you a student or a parent, and what would you like help with?")


class StartIn(BaseModel):
    channel: str = "text"


class MessageIn(BaseModel):
    text: str
    mode: str = "engine"   # engine | llm


class LinkIn(BaseModel):
    vapi_call_id: str


def _display_profile(s) -> dict[str, Any]:
    p = s.profile.known()
    if p.get("course_interest"):
        p["course_interest"] = [COURSE_BY_ID[c]["name"] if c in COURSE_BY_ID else "B.Tech" for c in p["course_interest"]]
    return p


def view(s) -> dict[str, Any]:
    return {"session_id": s.id, "channel": s.channel, "vapi_call_id": s.vapi_call_id, "current_agent": s.current_agent, "status": s.status,
            "profile": _display_profile(s), "transcript": s.transcript[-60:], "transfer": s.transfer, "recommended_courses": s.recommended_courses,
            "eligibility_checks": s.eligibility_checks[-6:], "tool_calls": s.tool_calls[-25:], "specialist_case": s.specialist_case,
            "started_at": s.started_at, "duration_seconds": round((s.ended_at or time.time()) - s.started_at)}


@router.post("")
def start(body: StartIn) -> dict[str, Any]:
    s = new_session(body.channel)
    if body.channel == "text":
        s.add("assistant", GREETING)
    T.run(s, "save_conversation", {})
    return {**view(s), "greeting": GREETING if body.channel == "text" else None,
            "llm_available": bool(settings.openai_api_key)}


@router.post("/{sid}/messages")
def message(sid: str, body: MessageIn) -> dict[str, Any]:
    s = get_session(sid)
    if s is None:
        raise HTTPException(404, "Session not found")
    if s.status == "completed":
        s.status = "active"
    text = body.text.strip()[:2000]
    if not text:
        raise HTTPException(400, "Empty message")
    if body.mode == "llm" and settings.openai_api_key:
        from app.engine.llm_agent import handle_message_llm
        try:
            out = handle_message_llm(s, text)
        except Exception as e:  # noqa: BLE001 — never lose the student's turn: fall back to the engine
            s.transcript.pop()  # remove the user line; engine re-adds it
            out = handle_message(s, text)
            out["llm_error"] = str(e)[:200]
    else:
        out = handle_message(s, text)
    return {**out, "state": view(s)}


@router.get("/{sid}")
def get(sid: str) -> dict[str, Any]:
    s = get_session(sid)
    if s is None:
        raise HTTPException(404, "Session not found")
    return view(s)


@router.post("/{sid}/link-vapi")
def link_vapi(sid: str, body: LinkIn) -> dict[str, Any]:
    s = get_session(sid)
    if s is None:
        raise HTTPException(404, "Session not found")
    existing = get_session(body.vapi_call_id)
    if existing and existing.id != s.id:
        # Vapi's webhooks arrived first: merge that session into this one
        s.transcript = existing.transcript or s.transcript
        s.profile, s.tool_calls, s.transfer, s.current_agent = existing.profile, existing.tool_calls, existing.transfer, existing.current_agent
        SESSIONS.pop(existing.id, None)
    s.vapi_call_id = body.vapi_call_id
    s.channel = "voice"
    VAPI_INDEX[body.vapi_call_id] = s.id
    T.run(s, "save_conversation", {})
    return view(s)


@router.post("/{sid}/end")
def end(sid: str) -> dict[str, Any]:
    s = get_session(sid)
    if s is None:
        raise HTTPException(404, "Session not found")
    s.status, s.ended_at = "completed", time.time()
    summ = T.run(s, "save_call_summary", {})
    T.run(s, "save_conversation", {})
    return {**view(s), "summary": summ.get("summary"), "outcome": summ.get("outcome")}
