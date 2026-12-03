"""Dashboard + knowledge APIs."""

from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Header, HTTPException

from app.config import settings
from app.engine.memory import SESSIONS
from app.knowledge.catalog import COURSE_BY_ID, COURSES, LATERAL_ENTRY
from app.knowledge.kb import KNOWLEDGE, SCHOLARSHIP_POLICY
from app.store import store

router = APIRouter(prefix="/api", tags=["dashboard"])


def _guard(token: str | None) -> None:
    if settings.admin_token and token != settings.admin_token:
        raise HTTPException(401, "Dashboard token required")


@router.get("/public/config")
def public_config() -> dict[str, Any]:
    return {"university": "Adamas University", "agent": "Tara",
            "voice": {"available": bool(settings.vapi_public_key and settings.vapi_assistant_id),
                      "public_key": settings.vapi_public_key, "assistant_id": settings.vapi_assistant_id},
            "llm_text_mode": bool(settings.openai_api_key), "store": store.kind}


@router.get("/dashboard/overview")
def overview(x_dashboard_token: str | None = Header(default=None)) -> dict[str, Any]:
    _guard(x_dashboard_token)
    convs = store.select("conversations", limit=2000)
    transfers = store.select("transfer_events", limit=2000)
    convs = [c for c in convs if (c.get("turns") or 0) > 0]
    total = len(convs)
    n_tr = len({t.get("session_id") for t in transfers})
    courses = Counter(cid for c in convs for cid in (c.get("courses") or []))
    interests = Counter(i for c in convs for i in ((c.get("profile") or {}).get("interests") or []))
    active = sum(1 for s in SESSIONS.values() if s.status == "active" and s.transcript and any(m["role"] == "user" for m in s.transcript))
    return {
        "conversations": total, "leads": store.count("leads"), "active_sessions": active,
        "completed_sessions": sum(1 for c in convs if c.get("status") == "completed"),
        "transfers": n_tr, "transfer_rate": round(100 * n_tr / total, 2) if total else 0.0,
        "primary_resolution_rate": round(100 * (total - n_tr) / total, 2) if total else 0.0,
        "courses_discussed": [{"course_id": k, "name": COURSE_BY_ID[k]["name"] if k in COURSE_BY_ID else k, "count": v} for k, v in courses.most_common(8)],
        "student_interests": [{"interest": k, "count": v} for k, v in interests.most_common(10)],
        "voice_sessions": sum(1 for c in convs if c.get("channel") == "voice"), "store": store.kind,
    }


@router.get("/dashboard/conversations")
def conversations(limit: int = 100, x_dashboard_token: str | None = Header(default=None)) -> list[dict[str, Any]]:
    _guard(x_dashboard_token)
    rows = store.select("conversations", limit=limit)
    summaries = {r.get("session_id"): r for r in store.select("conversation_summaries", limit=2000) if r.get("id") == r.get("session_id")}
    out = []
    for r in rows:
        if not r.get("turns"):
            continue
        sm = summaries.get(r["id"]) or {}
        out.append({"id": r["id"], "channel": r.get("channel"), "status": r.get("status"), "current_agent": r.get("current_agent"),
                    "transferred": r.get("transferred"), "turns": r.get("turns"), "started_at": r.get("started_at"), "ended_at": r.get("ended_at"),
                    "name": (r.get("profile") or {}).get("name"), "courses": [COURSE_BY_ID[c]["name"] for c in (r.get("courses") or []) if c in COURSE_BY_ID][:3],
                    "summary": sm.get("summary"), "outcome": sm.get("outcome") or r.get("outcome")})
    return out


@router.get("/dashboard/conversations/{cid}")
def conversation(cid: str, x_dashboard_token: str | None = Header(default=None)) -> dict[str, Any]:
    _guard(x_dashboard_token)
    rows = store.select("conversations", {"id": cid}, limit=1)
    if not rows:
        raise HTTPException(404, "Not found")
    r = rows[0]
    summ = store.select("conversation_summaries", {"session_id": cid}, limit=10)
    summ.sort(key=lambda x: 0 if x.get("id") == cid else 1)  # the end-of-conversation summary first, specialist case records after
    tr = store.select("transfer_events", {"session_id": cid}, limit=5)
    tools = store.select("tool_logs", {"session_id": cid}, limit=200, order="created_at.asc")
    prof = dict(r.get("profile") or {})
    if prof.get("course_interest"):
        prof["course_interest"] = [COURSE_BY_ID[c]["name"] if c in COURSE_BY_ID else c for c in prof["course_interest"]]
    return {**r, "profile": prof, "summaries": summ, "transfer_events": tr,
            "tool_logs": [{"tool": t.get("tool_name"), "agent": t.get("agent"), "ok": t.get("success"), "ms": t.get("duration_ms"), "args": t.get("arguments")} for t in tools]}


@router.get("/dashboard/transfers")
def transfers(x_dashboard_token: str | None = Header(default=None)) -> dict[str, Any]:
    _guard(x_dashboard_token)
    ev = store.select("transfer_events", limit=1000)
    convs = [c for c in store.select("conversations", limit=2000) if c.get("turns")]
    total = len(convs)
    sessions_tr = {e.get("session_id") for e in ev}
    reasons = Counter(e.get("reason_code") for e in ev)
    summaries = store.select("conversation_summaries", limit=2000)
    spec_res = sum(1 for s in summaries if s.get("resolved_by") == "specialist" and s.get("outcome") in ("specialist_case_created", "transferred_to_specialist"))
    return {"total_transfers": len(sessions_tr), "total_conversations": total,
            "transfer_percentage": round(100 * len(sessions_tr) / total, 2) if total else 0.0, "target_percentage": 1.0,
            "reasons": [{"reason": k, "count": v} for k, v in reasons.most_common()],
            "primary_resolutions": total - len(sessions_tr), "specialist_resolutions": max(spec_res, len(sessions_tr)),
            "events": [{"session_id": e.get("session_id"), "reason_code": e.get("reason_code"), "unresolved_issue": e.get("unresolved_issue"),
                        "created_at": e.get("created_at"), "channel": e.get("channel")} for e in ev[:50]]}


@router.get("/knowledge/courses")
def courses() -> list[dict[str, Any]]:
    return [{k: c[k] for k in ("id", "name", "school", "level", "duration_years", "fee_first_sem", "fee_total", "interest_tags", "career_paths")}
            | {"eligibility": c["eligibility"]["official_text"], "eligibility_published": c["eligibility"]["published"], "entrance": c["eligibility"]["entrance_any"]}
            for c in COURSES]


@router.get("/knowledge/items")
def knowledge() -> dict[str, Any]:
    return {"items": KNOWLEDGE, "scholarship_policy": SCHOLARSHIP_POLICY, "lateral_entry": LATERAL_ENTRY,
            "status_counts": Counter(x["verification_status"] for x in KNOWLEDGE)}
