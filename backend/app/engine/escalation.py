"""Escalation evaluation engine (Part 12). Escalation is the exception, not the default.

The evaluator answers one question: does this situation *genuinely* need the Core Admissions
specialist? Difficulty, confusion, objections, fees, eligibility, comparisons, competitors and
recommendations are all the primary counsellor's job and never justify a transfer on their own.
"""

from __future__ import annotations

from typing import Any

from app.engine.memory import Session

JUSTIFIED = {
    "explicit_request": "The student has clearly and repeatedly asked for the specialist after the counsellor offered to help.",
    "exceptional_admission_decision": "The student is asking for an exception to published criteria — a decision only the admissions authority can take.",
    "official_authority_required": "The issue needs an official determination (e.g., migration credit equivalence, refund or fee dispute, formal grievance) that the counsellor has no authority to make.",
    "unresolved_after_attempts": "The same issue remains unresolved after repeated clarification and retrieval attempts.",
    "high_risk": "A safety or welfare issue (harassment, ragging, threat) that needs specialist handling and a formal record.",
}

NOT_REASONS = {
    "difficult_question", "multiple_questions", "uncommon_question", "needs_calculation", "course_comparison",
    "data_retrieval", "student_confused", "objection", "fees", "scholarships", "placement", "eligibility",
    "competitor", "recommendation", "financial_concern", "career", "unknown_information", "complaint_minor",
}

AUTHORITY_ISSUES = {"migration_credit_decision", "refund_dispute", "fee_dispute", "admission_cancellation",
                    "formal_grievance", "equivalence_decision", "document_dispute"}
HIGH_RISK_ISSUES = {"harassment", "ragging", "threat", "safety_incident"}


def evaluate(session: Session, *, issue: str | None = None, reason: str | None = None) -> dict[str, Any]:
    checks: list[str] = []
    blocked: list[str] = []
    code: str | None = None
    issue = (issue or "").strip().lower() or None
    reason_l = (reason or "").strip().lower()

    if reason_l in NOT_REASONS or (issue in NOT_REASONS):
        blocked.append(f"'{reason_l or issue}' is a primary-counsellor responsibility, not an escalation reason")

    if issue in HIGH_RISK_ISSUES or reason_l == "high_risk":
        code = "high_risk"
        checks.append("high-risk welfare/safety category")
    elif session.exception_requests >= 2:
        code = "exceptional_admission_decision"
        checks.append(f"exception requested {session.exception_requests}x after criteria and alternatives were explained")
    elif issue in AUTHORITY_ISSUES and session.unresolved.get(issue, 0) >= 1:
        code = "official_authority_required"
        checks.append(f"'{issue}' needs an official decision; counsellor already explained the process")
    elif session.specialist_requests >= 2 or (reason_l == "explicit_request" and session.specialist_requests >= 2):
        code = "explicit_request"
        checks.append(f"specialist requested {session.specialist_requests}x")
    elif issue and session.unresolved.get(issue, 0) >= 3 and issue not in NOT_REASONS:
        code = "unresolved_after_attempts"
        checks.append(f"'{issue}' unresolved after {session.unresolved[issue]} attempts")

    if code is None:
        if session.specialist_requests == 1:
            blocked.append("first specialist request: counsellor should offer to resolve it first")
        if session.exception_requests == 1:
            blocked.append("first exception request: explain criteria and alternatives first")
        if issue in AUTHORITY_ISSUES:
            blocked.append("explain the official process before transferring")
        if not blocked:
            blocked.append("no escalation criterion met — continue resolving with tools and knowledge")
    should = code is not None
    return {
        "should_escalate": should,
        "reason_code": code,
        "reason": JUSTIFIED.get(code or "", None),
        "checks": checks,
        "blocked_by": [] if should else blocked,
        "attempts": dict(session.unresolved),
    }


def handoff_packet(session: Session, reason_code: str, unresolved_issue: str) -> dict[str, Any]:
    p = session.profile.known()
    last_msgs = [f"{m['role']}: {m['text']}" for m in session.transcript[-12:]]
    return {
        "session_id": session.id,
        "transfer_reason_code": reason_code,
        "transfer_reason": JUSTIFIED.get(reason_code, reason_code),
        "unresolved_issue": unresolved_issue,
        "student_profile": p,
        "courses_discussed": session.recommended_courses,
        "eligibility_checks": session.eligibility_checks[-5:],
        "objections": session.objections,
        "answered_topics": session.answered_topics,
        "recent_transcript": last_msgs,
        "full_transcript_turns": len(session.transcript),
    }
