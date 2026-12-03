"""Session memory: the structured student profile and conversation state (Part 10)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class StudentProfile:
    name: str | None = None
    user_type: str = "student"           # student | parent | applicant | existing_student | other
    qualification: str | None = None     # class12 | graduate | diploma | postgraduate
    stream: str | None = None            # science | commerce | arts
    subjects: list[str] = field(default_factory=list)
    missing_subjects: list[str] = field(default_factory=list)
    marks_12: float | None = None
    marks_ug: float | None = None
    subject_marks: dict[str, float] = field(default_factory=dict)
    cgpa: float | None = None
    ug_degree: str | None = None
    passing_year: int | None = None
    gap_years: float | None = None
    interests: list[str] = field(default_factory=list)
    career_goal: str | None = None
    budget: dict[str, Any] | None = None
    location: str | None = None
    course_interest: list[str] = field(default_factory=list)
    entrance: dict[str, float] = field(default_factory=dict)
    open_schooling: bool = False
    failed_subject: bool = False
    concerns: list[str] = field(default_factory=list)
    emotional_state: str = "neutral"
    admission_stage: str = "exploring"   # exploring | shortlisting | deciding | applying | applied

    def known(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v not in (None, [], {}, False, "")}


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    channel: str = "text"                # text | voice
    vapi_call_id: str | None = None
    current_agent: str = "primary"       # single assistant: Tara
    started_at: float = field(default_factory=time.time)
    ended_at: float | None = None
    profile: StudentProfile = field(default_factory=StudentProfile)
    transcript: list[dict[str, Any]] = field(default_factory=list)
    answered_topics: list[str] = field(default_factory=list)
    recommended_courses: list[str] = field(default_factory=list)
    eligibility_checks: list[dict[str, Any]] = field(default_factory=list)
    objections: list[str] = field(default_factory=list)
    unresolved: dict[str, int] = field(default_factory=dict)   # issue -> attempts
    specialist_requests: int = 0
    exception_requests: int = 0
    transfer: dict[str, Any] | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    last_question: str | None = None
    last_tree: str | None = None
    focus_course: str | None = None
    specialist_case: dict[str, Any] | None = None
    status: str = "active"               # active | completed
    outcome: str | None = None

    def add(self, role: str, text: str, **meta: Any) -> None:
        self.transcript.append({"role": role, "agent": self.current_agent if role == "assistant" else None,
                                "text": text, "ts": time.time(), **meta})

    def user_messages(self) -> list[str]:
        return [m["text"] for m in self.transcript if m["role"] == "user"]

    def snapshot(self) -> dict[str, Any]:
        d = asdict(self)
        d["profile_known"] = self.profile.known()
        return d


SESSIONS: dict[str, Session] = {}
VAPI_INDEX: dict[str, str] = {}   # vapi call id -> session id


def new_session(channel: str = "text") -> Session:
    s = Session(channel=channel)
    SESSIONS[s.id] = s
    return s


def get_session(sid: str) -> Session | None:
    if sid in SESSIONS:
        return SESSIONS[sid]
    if sid in VAPI_INDEX:
        return SESSIONS.get(VAPI_INDEX[sid])
    return None


def session_for_vapi(call_id: str) -> Session:
    s = get_session(call_id)
    if s is None:
        s = new_session("voice")
        s.vapi_call_id = call_id
        VAPI_INDEX[call_id] = s.id
    return s
