"""Vapi server URL: tool calls for the single Aria assistant + call events.

Shapes follow docs.vapi.ai: a POST body {"message": {...}}; tool calls come as message.type
"tool-calls" with toolCallList[{id, function:{name, arguments}}]; the response is
{"results": [{"toolCallId": id, "result": "<string>"}]}.
"""

from __future__ import annotations

import hmac
import json
import logging
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.config import settings
from app.engine.memory import Session, VAPI_INDEX, get_session, session_for_vapi
from app.tools import registry as T

log = logging.getLogger("adamas.vapi")
router = APIRouter(prefix="/api/vapi", tags=["vapi"])


def _auth(request: Request) -> None:
    secret = settings.vapi_webhook_secret
    if not secret:
        return  # demo mode: open (set VAPI_WEBHOOK_SECRET in production)
    got = request.headers.get("x-vapi-secret") or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(got.encode(), secret.encode()):
        raise HTTPException(401, "Bad Vapi secret")


def _session(message: dict[str, Any]) -> Session:
    call = message.get("call") or {}
    call_id = str(call.get("id") or "unknown-call")
    if call_id in VAPI_INDEX:
        return get_session(call_id)  # type: ignore[return-value]
    # the browser can pre-create a session and pass its id as a variable / metadata
    vv = ((call.get("assistantOverrides") or {}).get("variableValues") or {})
    sid = vv.get("session_id") or (call.get("metadata") or {}).get("session_id")
    s = get_session(sid) if sid else None
    if s is not None:
        s.vapi_call_id, s.channel = call_id, "voice"
        VAPI_INDEX[call_id] = s.id
        return s
    return session_for_vapi(call_id)


def _agent_from(message: dict[str, Any]) -> str:
    return "primary"


@router.post("/tools")
async def tools(request: Request) -> dict[str, Any]:
    _auth(request)
    body = await request.json()
    message = body.get("message") or body
    s = _session(message)
    results = []
    for item in message.get("toolCallList") or message.get("toolCalls") or []:
        fn = item.get("function") or {}
        name = fn.get("name") or item.get("name")
        args = fn.get("arguments", item.get("arguments")) or {}
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except ValueError:
                args = {}
        out = T.run(s, name, args)
        results.append({"toolCallId": item.get("id"), "result": json.dumps(out, default=str)[:3800]})
    return {"results": results}


@router.post("/events")
async def events(request: Request) -> dict[str, Any]:
    _auth(request)
    body = await request.json()
    m = body.get("message") or body
    kind = str(m.get("type") or "")
    if kind == "tool-calls":
        return await tools(request)
    s = _session(m)
    if kind == "transcript" and m.get("transcriptType") == "final" and m.get("transcript"):
        role = "user" if m.get("role") == "user" else "assistant"
        s.add(role, m["transcript"], source="vapi")
        if role == "user":
            from app.engine.counsellor import analyse
            analyse(s, m["transcript"])  # keep the structured profile current between tool calls
    elif kind == "status-update" and m.get("status") == "ended":
        s.status, s.ended_at = "completed", time.time()
    elif kind == "end-of-call-report":
        s.status, s.ended_at = "completed", time.time()
        analysis = m.get("analysis") or {}
        T.run(s, "save_call_summary", {"summary": analysis.get("summary"), "outcome": "admissions_office_case_created" if s.specialist_case else "resolved_by_aria"})
        artifact = m.get("artifact") or {}
        if artifact.get("transcript") and not any(x.get("source") == "vapi" for x in s.transcript):
            s.add("assistant", artifact["transcript"], source="vapi-report")
    T.run(s, "save_conversation", {})
    return {"ok": True}
