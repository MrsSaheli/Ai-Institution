"""Core Admissions AI Specialist (Agent 2). Receives the full handoff packet, never makes the student
repeat themselves, and handles the rare cases the primary counsellor genuinely couldn't close:
exception reviews, migration equivalence, formal grievances / disputes, safety reports and explicit
requests. It is an AI and says so; it does not pretend a human has joined, and it does not invent
authority it doesn't have — it builds a formal case record for the admissions office instead."""

from __future__ import annotations

import re
from typing import Any

from app.engine.memory import Session
from app.knowledge.catalog import COURSE_BY_ID
from app.tools import registry as T

NAME = "Core Admissions Specialist AI"


def _profile_line(s: Session) -> str:
    p = s.profile
    bits = []
    if p.name:
        bits.append(p.name)
    if p.qualification:
        bits.append({"class12": "Class 12", "graduate": "graduate", "diploma": "diploma holder", "postgraduate": "postgraduate"}[p.qualification])
    if p.stream:
        bits.append(p.stream)
    if p.subjects:
        sub = set(p.subjects)
        bits.append("PCMB" if {"physics", "chemistry", "mathematics", "biology"} <= sub else "PCM" if {"physics", "chemistry", "mathematics"} <= sub
                    else "PCB" if {"physics", "chemistry", "biology"} <= sub else ", ".join(x.title() for x in p.subjects[:4]))
    if p.marks_12:
        bits.append(f"Class 12 {p.marks_12:g}%")
    if p.marks_ug:
        bits.append(f"UG {p.marks_ug:g}%")
    if s.focus_course and s.focus_course in COURSE_BY_ID:
        bits.append("interested in " + COURSE_BY_ID[s.focus_course]["name"])
    return ", ".join(bits)


def introduce(s: Session) -> str:
    ctx = T.run(s, "get_handoff_context", {})
    code = s.transfer["reason_code"]
    who = _profile_line(s)
    opener = f"Hi, I'm the {NAME} — also an AI, not a person. I have the full conversation" + (f" ({who})" if who else "") + ", so you won't need to repeat anything."
    issue = s.transfer.get("unresolved_issue") or "your request"
    if code == "exceptional_admission_decision":
        cid = s.focus_course
        c = COURSE_BY_ID.get(cid) if cid else None
        T.run(s, "create_specialist_case", {"case_type": "eligibility_exception_review",
                                            "details": f"Requests consideration for {c['name'] if c else 'a programme'} despite not meeting: "
                                                       + "; ".join(e for e in [c["eligibility"]["official_text"]] if c) + f". Profile: {who}."})
        case = s.specialist_case
        body = (f"You've asked for an exception to the published criteria{(' for ' + c['name']) if c else ''}. I need to be honest with you: neither I nor the counsellor can grant one — "
                "only the university's admissions authority can, and published minimums are usually applied strictly, so please don't count on it.\n\n"
                f"What I've done: I've created a formal exception-review record (reference {case['case_id']}) with your marks, subjects and the programme, so the admissions office has your case in full. "
                "To pursue it, call 1800 419 7423 or the helpdesk 9073905727, quote that reference, and ask whether the programme has any provision for relaxation (for example a category relaxation or a bridge course). Have your mark sheets ready.\n\n"
                "In parallel — so you don't lose time — I'd secure a seat in one of the eligible alternatives the counsellor suggested.")
        q = "Would you like me to go through the strongest alternative with you, including fees and scholarship?"
    elif code == "official_authority_required":
        if "migration" in issue.lower() or "credit" in issue.lower():
            T.run(s, "create_specialist_case", {"case_type": "migration_equivalence", "details": f"Migration/credit equivalence request. {issue}. Profile: {who}."})
            body = ("Credit transfer and the semester you'd join are decided by the university's Equivalence Committee — that's an official determination, so I won't guess at it. "
                    f"I've opened a migration-equivalence record (reference {s.specialist_case['case_id']}).\n\n"
                    "For the committee you'll need: (1) mark sheets for every semester completed, (2) the detailed syllabus of your current programme, (3) a migration certificate / NOC from your current university, "
                    "(4) your Class 10 and 12 certificates. Remember the official rule: your current programme must have the same entry eligibility as the Adamas programme.")
            q = "Which semester have you completed, and which programme are you in now? I'll add it to the record so the committee has everything."
        else:
            T.run(s, "create_specialist_case", {"case_type": "formal_grievance_or_dispute", "details": f"{issue}. Profile: {who}."})
            body = (f"This needs an official decision, so I've recorded it formally (reference {s.specialist_case['case_id']}). "
                    "Please send a written request to the admissions/accounts office through the helpdesk (9073905727) or 1800 419 7423 with the reference, your application number, payment receipts and dates. "
                    "I can't promise the outcome, but a complete written record is what gets these resolved fastest.")
            q = "Would you like me to list exactly what to include in that written request?"
    elif code == "high_risk":
        T.run(s, "create_specialist_case", {"case_type": "welfare_safety_report", "details": f"{issue}. Profile: {who}."})
        body = ("Your safety comes first. If you're in immediate danger, call 112 now. The university's 24x7 Women Helpline is 8479918015, and the anti-ragging committee handles these reports — you can also reach the helpdesk at 9073905727. "
                f"I've recorded this as a welfare case (reference {s.specialist_case['case_id']}). You don't have to share anything you're not comfortable with.")
        q = "Are you safe right now? If you want, tell me what happened and when, and I'll add it to the record."
    else:
        body = "The counsellor said you'd like to work with me directly — I'm glad to help with anything, from eligibility and fees to unusual situations."
        q = "What's the main thing you'd like sorted out?"
    msg = opener + "\n\n" + body + "\n\n" + q
    s.add("assistant", msg, event="specialist_intro", context_received=bool(ctx.get("ok")))
    s.last_question = q
    return msg


def respond(s: Session, text: str) -> dict[str, Any]:
    from app.engine import counsellor as C

    before = len(s.tool_calls)
    a = C.analyse(s, text)
    n = a["_norm"]
    replies = []
    if re.search(r"\b(alternative|option|yes|sure|okay|ok|please)\b", n) and s.transfer and s.transfer["reason_code"] == "exceptional_admission_decision" and not a["_facts"]["courses"]:
        cid = s.focus_course
        tags = COURSE_BY_ID[cid]["interest_tags"] if cid in COURSE_BY_ID else []
        recs = [r for r in T.run(s, "recommend_courses", {"interests": tags, "published_only": True, "similar_to": cid}).get("recommendations", []) if r["course_id"] != cid]
        if recs:
            r = recs[0]
            sch = T.run(s, "get_scholarship_information", {"course": r["course_id"]})
            msg = (f"The strongest alternative for you is {r['name']} ({r['eligibility_status'].replace('_', ' ')}): {r['duration_years']:g} years, "
                   f"{C.inr(r['fee_total'])} in total on the 2026 schedule. It leads to {', '.join(r['career_paths'][:3])}.")
            if sch.get("best"):
                msg += f" Scholarship you appear to qualify for: {sch['best']['name']} — {sch['best']['detail']}."
            msg += " Securing this seat doesn't stop your exception review from going ahead."
            s.add("assistant", msg)
            replies.append({"agent": "specialist", "text": msg})
    elif s.specialist_case and s.specialist_case["type"] == "migration_equivalence" and (a["_facts"]["courses"] or re.search(r"semester|year|universit", n)):
        s.specialist_case["details"] += f" | Student added: {text}"
        msg = ("Thanks — I've added that to your migration record. Next step: share the record reference with the helpdesk (9073905727) and submit the documents I listed; the Equivalence Committee will tell you the semester and credits. "
               "Anything else you'd like me to check, such as fees or hostel for the new programme?")
        s.add("assistant", msg)
        replies.append({"agent": "specialist", "text": msg})
    if not replies:
        t = C.compose(s, a, agent="specialist")
        if t.escalate:  # already with the specialist: never loop; handle in place
            t.say("I've noted this on your record, and the admissions office can act on it — helpdesk 9073905727.")
        q = t.questions[0] if t.questions else None
        msg = ("\n\n".join(t.parts) + ("\n\n" + q if q else "")).strip()
        s.add("assistant", msg, intents=a["intents"], trees=t.trees)
        replies.append({"agent": "specialist", "text": msg})
    T.run(s, "save_conversation", {})
    tools_used = [c["tool"] for c in s.tool_calls[before:]]
    return {"session_id": s.id, "replies": replies, "current_agent": s.current_agent, "intents": a["intents"], "underlying": a["underlying"],
            "trees": ["specialist"], "tools_used": tools_used, "escalation": None, "decision_path": ["specialist handling with full handoff context"],
            "profile": s.profile.known(), "transfer": s.transfer}
