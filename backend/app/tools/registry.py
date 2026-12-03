"""Backend tools (Part 15). The same functions serve the Vapi voice agents (via /api/vapi/tools),
the optional LLM text mode and the deterministic decision engine. Every call is logged."""

from __future__ import annotations

import difflib
import time
from typing import Any, Callable

from app.engine import eligibility as elig
from app.engine import escalation, finance, recommend
from app.engine.memory import Session
from app.engine.parsing import _norm, extract_all, extract_courses
from app.knowledge.catalog import COURSE_BY_ID, COURSES, LATERAL_ENTRY
from app.knowledge.kb import KNOWLEDGE, SCHOLARSHIP_POLICY, search_kb
from app.store import store

ToolFn = Callable[[Session, dict[str, Any]], dict[str, Any]]
TOOLS: dict[str, ToolFn] = {}
SCHEMAS: dict[str, dict[str, Any]] = {}


def tool(name: str, description: str, params: dict[str, Any] | None = None, required: list[str] | None = None):
    def deco(fn: ToolFn) -> ToolFn:
        TOOLS[name] = fn
        SCHEMAS[name] = {"name": name, "description": description,
                         "parameters": {"type": "object", "properties": params or {}, "required": required or []}}
        return fn
    return deco


def resolve_course(name: str | None) -> str | None:
    if not name:
        return None
    if name in COURSE_BY_ID:
        return name
    found = extract_courses(_norm(name))
    if found and found[0] in COURSE_BY_ID:
        return found[0]
    names = {c["name"].lower(): c["id"] for c in COURSES}
    best = difflib.get_close_matches(name.lower(), list(names), n=1, cutoff=0.55)
    return names[best[0]] if best else None


def _kb(category: str) -> list[dict[str, Any]]:
    return [{"info": x["information"], "status": x["verification_status"], "source": x["source_url"]} for x in KNOWLEDGE if x["category"] == category]


def _profile_from_args(s: Session, a: dict[str, Any]) -> None:
    """Merge structured arguments the LLM passes into the session profile (no repeat questions later)."""
    p = s.profile
    mapping = {"marks_12": "marks_12", "class12_percentage": "marks_12", "marks_ug": "marks_ug", "graduation_percentage": "marks_ug",
               "qualification": "qualification", "stream": "stream", "ug_degree": "ug_degree", "name": "name", "cgpa": "cgpa",
               "career_goal": "career_goal", "location": "location", "gap_years": "gap_years", "user_type": "user_type", "passing_year": "passing_year"}
    for k, attr in mapping.items():
        if a.get(k) not in (None, ""):
            setattr(p, attr, a[k])
    if isinstance(a.get("subjects"), list):
        p.subjects = sorted(set(p.subjects) | {x.lower() for x in a["subjects"]})
    elif isinstance(a.get("subjects"), str) and a["subjects"]:
        ex = extract_all(a["subjects"])
        p.subjects = sorted(set(p.subjects) | set(ex["subjects"]))
        p.stream = p.stream or ex["stream"]
    if isinstance(a.get("subject_marks"), dict):
        p.subject_marks.update({k.lower(): float(v) for k, v in a["subject_marks"].items()})
    if isinstance(a.get("interests"), list):
        p.interests = list(dict.fromkeys(p.interests + [x.lower() for x in a["interests"]]))
    for ek in ("jee_main_rank", "wbjee_rank", "cat_percentile", "mat_percentile", "auat_percent", "clat_score", "gate_score"):
        if a.get(ek) not in (None, ""):
            p.entrance[ek] = float(a[ek])
    if a.get("budget_amount"):
        p.budget = {"amount": float(a["budget_amount"]), "period": a.get("budget_period", "year")}
    if a.get("open_schooling") is not None:
        p.open_schooling = bool(a["open_schooling"])


def run(s: Session, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    args = args or {}
    fn = TOOLS.get(name)
    agent = s.current_agent
    started = time.perf_counter()
    if fn is None:
        result: dict[str, Any] = {"ok": False, "error": f"Unknown tool {name}"}
    else:
        try:
            result = fn(s, args)
        except Exception as e:  # noqa: BLE001
            result = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    ms = round((time.perf_counter() - started) * 1000, 1)
    s.tool_calls.append({"tool": name, "args": args, "ok": result.get("ok", True), "ms": ms, "agent": agent})
    store.insert("tool_logs", {"session_id": s.id, "agent": agent, "tool_name": name, "arguments": args,
                               "result": result, "success": result.get("ok", True) is not False, "duration_ms": ms})
    return result


# ---------------------------------------------------------------- course tools
COURSE_PARAM = {"course": {"type": "string", "description": "Course name or id as the student said it, e.g. 'B.Tech CSE AI ML', 'BBA', 'MBA'"}}
PROFILE_PARAMS = {
    "qualification": {"type": "string", "enum": ["class12", "graduate", "diploma", "postgraduate"]},
    "stream": {"type": "string", "enum": ["science", "commerce", "arts"]},
    "subjects": {"type": "array", "items": {"type": "string"}, "description": "Class 12 subjects, lowercase, e.g. ['physics','chemistry','mathematics']"},
    "marks_12": {"type": "number", "description": "Class 12 aggregate percentage"},
    "marks_ug": {"type": "number", "description": "Graduation aggregate percentage"},
    "ug_degree": {"type": "string", "description": "Degree and subject, e.g. 'bsc physics', 'bcom', 'btech cse'"},
    "subject_marks": {"type": "object", "description": "Per-subject percentages, e.g. {'mathematics': 62}"},
    "entrance_scores": {"type": "object", "description": "Optional: jee_main_rank, wbjee_rank, cat_percentile, mat_percentile, auat_percent, clat_score, gate_score"},
    "open_schooling": {"type": "boolean"},
}


@tool("search_courses", "Search Adamas programmes by keyword, level or interest. Returns ids and names.",
      {"query": {"type": "string"}, "level": {"type": "string", "enum": ["UG", "PG", "Diploma", "PG Diploma"]}, "school": {"type": "string"}})
def search_courses(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    q = _norm(a.get("query", ""))
    tags = recommend.extract_interests(q)
    ids = set(extract_courses(q))
    out = []
    for c in COURSES:
        if a.get("level") and c["level"] != a["level"]:
            continue
        if a.get("school") and a["school"].lower() not in c["school"].lower() and a["school"].upper() != c["school_code"]:
            continue
        hit = c["id"] in ids or (tags and set(tags) & set(c["interest_tags"])) or (q and q in c["name"].lower()) or not q
        if hit:
            out.append({"id": c["id"], "name": c["name"], "level": c["level"], "years": c["duration_years"], "school": c["school"]})
    return {"ok": True, "count": len(out), "courses": out[:25]}


@tool("get_course_details", "Full verified details of one programme: duration, school, eligibility text, 2026 fees, careers.", COURSE_PARAM, ["course"])
def get_course_details(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course"))
    if not cid:
        return {"ok": False, "error": "I couldn't match that programme. Try search_courses."}
    c = COURSE_BY_ID[cid]
    s.focus_course = cid
    return {"ok": True, "course": {k: c[k] for k in ("id", "name", "school", "department", "level", "duration_years", "career_paths", "notes", "lateral_entry")},
            "eligibility": c["eligibility"]["official_text"] or "Not published in the official eligibility table",
            "entrance": c["eligibility"]["entrance_any"], "fees": finance.fee_details(cid),
            "career_paths_status": "general guidance (typical roles), not a university claim", "source": c["eligibility"]["source"] or c["source"]}


@tool("recommend_courses", "Rank 3-5 suitable programmes using eligibility, interests, career goal and budget. Pass whatever is known.",
      {"interests": {"type": "array", "items": {"type": "string"}}, "career_goal": {"type": "string"}, "level": {"type": "string", "enum": ["UG", "PG", "Diploma"]},
       "budget_amount": {"type": "number", "description": "Rupees"}, "similar_to": {"type": "string", "description": "Optional course to find alternatives close to"}, "budget_period": {"type": "string", "enum": ["year", "semester", "total"]}, **PROFILE_PARAMS})
def recommend_courses(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    internal = "similar_to" in a or "published_only" in a   # alternative search: don't treat course tags as the student's interests
    _profile_from_args(s, {k: v for k, v in a.items() if not (internal and k == "interests")})
    p = s.profile.known()
    interests = a.get("interests") if isinstance(a.get("interests"), list) and a.get("interests") and "published_only" in a else None
    interests = interests or s.profile.interests or recommend.extract_interests(_norm(" ".join(a.get("interests") or []) + " " + (a.get("career_goal") or "")))
    recs = recommend.recommend(p, interests, limit=int(a.get("limit", 4)), level=a.get("level"), published_only=bool(a.get("published_only")), similar_to=resolve_course(a.get("similar_to")) if a.get("similar_to") else None)
    for r in recs:
        if r["course_id"] not in s.recommended_courses:
            s.recommended_courses.append(r["course_id"])
    return {"ok": True, "recommendations": recs, "used_profile": p,
            "note": "Eligibility first, then interest/career/budget fit. Career paths are general guidance."}


@tool("compare_courses", "Side-by-side comparison of 2-3 programmes for this student.",
      {"courses": {"type": "array", "items": {"type": "string"}}}, ["courses"])
def compare_courses(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    ids = [x for x in (resolve_course(n) for n in a.get("courses", [])) if x]
    if len(ids) < 2:
        return {"ok": False, "error": "Need two recognisable programmes to compare."}
    return {"ok": True, **recommend.compare(ids, s.profile.known())}


# ---------------------------------------------------------------- eligibility tools
@tool("check_eligibility", "Deterministically check a student against the official eligibility rules for a programme. Never decide eligibility yourself.",
      {**COURSE_PARAM, **PROFILE_PARAMS, "marks_obtained": {"type": "number"}, "marks_total": {"type": "number"},
       "gap_years": {"type": "number"}, "failed_subject": {"type": "boolean"}}, ["course"])
def check_eligibility(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    if isinstance(a.get("entrance_scores"), dict):
        a = {**a, **a["entrance_scores"]}
    if a.get("marks_obtained") and a.get("marks_total"):
        calc = elig.percentage(float(a["marks_obtained"]), float(a["marks_total"]))
        if calc["ok"]:
            a = {**a, ("marks_ug" if a.get("qualification") in ("graduate",) else "marks_12"): calc["percentage"]}
    _profile_from_args(s, a)
    if a.get("failed_subject") is not None:
        s.profile.failed_subject = bool(a["failed_subject"])
    raw = a.get("course") or ""
    if _norm(raw).strip() in ("btech", "b tech", "engineering"):
        res = [elig.check("btech-cse", s.profile.known()), elig.check("btech-civil", s.profile.known())]
        s.eligibility_checks.extend({"course_id": r["course_id"], "status": r["status"]} for r in res)
        return {"ok": True, "family": "B.Tech", "results": res,
                "note": "CSE & its specialisations need 60%; Civil/Mechanical/Electrical/ECE need 55%; both need Physics + Mathematics + one of Chemistry/Biotechnology/Biology/Technical Vocational (45% each)."}
    cid = resolve_course(raw)
    if not cid:
        return {"ok": False, "error": "Unknown programme"}
    s.focus_course = cid
    res = elig.check(cid, s.profile.known())
    s.eligibility_checks.append({"course_id": cid, "status": res["status"]})
    if res["status"] == "not_eligible":
        prof = s.profile.known()
        alts = recommend.recommend(prof, COURSE_BY_ID[cid]["interest_tags"], limit=3, exclude=[cid], published_only=True, similar_to=cid)
        if len(alts) < 2 and s.profile.interests:
            alts += [x for x in recommend.recommend(prof, s.profile.interests, limit=3, exclude=[cid], published_only=True) if x not in alts]
        if len(alts) < 2:
            alts += [x for x in recommend.recommend(prof, [], limit=4, exclude=[cid], published_only=True, level=COURSE_BY_ID[cid]["level"]) if x not in alts]
        alts = alts[:3]
        res["alternatives"] = [{"course_id": x["course_id"], "name": x["name"], "status": x["eligibility_status"]} for x in alts]
    return {"ok": True, **res}


@tool("get_eligibility_requirements", "Official eligibility text and entrance requirements for a programme.", COURSE_PARAM, ["course"])
def get_eligibility_requirements(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course"))
    if not cid:
        return {"ok": False, "error": "Unknown programme"}
    e = COURSE_BY_ID[cid]["eligibility"]
    return {"ok": True, "course": COURSE_BY_ID[cid]["name"], "published": e["published"], "official_text": e["official_text"],
            "entrance_any": e["entrance_any"], "interpreted_rule": e["interpreted"], "source": e["source"],
            "lateral_entry": LATERAL_ENTRY["btech"] if COURSE_BY_ID[cid]["lateral_entry"] else None}


@tool("calculate_percentage", "Exact percentage from marks obtained and total.",
      {"obtained": {"type": "number"}, "total": {"type": "number"}, "level": {"type": "string", "enum": ["12", "ug"]}}, ["obtained", "total"])
def calculate_percentage(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    r = elig.percentage(float(a["obtained"]), float(a["total"]))
    if r["ok"]:
        if a.get("level") == "ug":
            s.profile.marks_ug = r["percentage"]
        else:
            s.profile.marks_12 = r["percentage"]
    return r


@tool("check_lateral_entry", "Check B.Tech 2nd-year lateral entry (diploma / B.Sc with Maths) against the official regulation.",
      {"qualification": {"type": "string", "enum": ["diploma", "graduate"]}, "marks": {"type": "number"}, "cgpa": {"type": "number"}, "ug_degree": {"type": "string"}})
def check_lateral_entry(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    _profile_from_args(s, a)
    p = s.profile.known()
    if a.get("marks") is not None:
        p["marks_ug"] = float(a["marks"])
        s.profile.marks_ug = float(a["marks"])
    return {"ok": True, **elig.lateral_entry_check(p), "migration": LATERAL_ENTRY["migration"]}


# ---------------------------------------------------------------- admission tools
@tool("get_admission_information", "Verified admission facts by topic: routes, entrance, documents, gap, lateral, migration, international, payment.",
      {"topic": {"type": "string"}}, ["topic"])
def get_admission_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    items = search_kb(None, a.get("topic", "admission"))
    items = [x for x in items if x["category"] in ("admission", "documents", "fees", "contact")] or search_kb("admission")
    return {"ok": True, "items": [{"info": x["information"], "status": x["verification_status"], "source": x["source_url"]} for x in items[:5]]}


@tool("get_admission_process", "Step-by-step admission process for a programme (entrance tests included).", COURSE_PARAM)
def get_admission_process(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course")) if a.get("course") else s.focus_course
    c = COURSE_BY_ID.get(cid) if cid else None
    steps = [
        "Check eligibility for the programme (I can do this with you now).",
        "Apply online at admissions.adamasuniversity.ac.in ('Book Your Seat Today'), or request a call back there.",
    ]
    if c and c["eligibility"]["entrance_any"]:
        steps.append(f"Qualify one of the accepted tests: {', '.join(c['eligibility']['entrance_any'])} (AUAT is Adamas's own test).")
    elif c and c["id"].startswith("btech"):
        steps.append("B.Tech seats are also filled through WBJEE counselling (West Bengal) or JEE Main; a good rank can earn a scholarship.")
    steps += ["Document verification (mark sheets, ID, photographs, certificates).",
              "Pay the booking/admission fee by the deadline to confirm your seat — scholarships tied to AUAT need payment by the fee deadline.",
              "Claim the single best scholarship you qualify for."]
    return {"ok": True, "course": c["name"] if c else None, "steps": steps, "status": "general_guidance built from official pages",
            "deadline": "No closing date is published on the portal pages checked; admissions shows 'Admissions Open'. Call 1800 419 7423 for current dates.",
            "source": "https://admissions.adamasuniversity.ac.in/"}


@tool("get_application_information", "How to apply, the portal, booking amount guidance and whether application status can be checked.")
def get_application_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "portal": "https://admissions.adamasuniversity.ac.in/",
            "items": [x["information"] for x in KNOWLEDGE if x["id"] in ("contact-portal", "adm-open", "adm-payment-scheme-2026", "contact-phone", "contact-helpdesk")],
            "application_status_lookup": "Not connected. This assistant cannot see the official application system, so it must not claim to check a status."}


# ---------------------------------------------------------------- financial tools
@tool("get_fee_details", "Official 2026 fee schedule for a programme: 1st semester, total, average per year (calculated).", COURSE_PARAM, ["course"])
def get_fee_details(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course"))
    if not cid:
        return {"ok": False, "error": "Unknown programme"}
    s.focus_course = cid
    out = finance.fee_details(cid)
    out["cheaper_related_options"] = finance.cheaper_alternatives(cid)
    return out


@tool("get_scholarship_information", "Scholarships the student appears to qualify for under the official 2026-27 policy, with calculated amounts where the base is stated.",
      {**COURSE_PARAM, **PROFILE_PARAMS, "jee_main_rank": {"type": "number"}, "wbjee_rank": {"type": "number"}, "auat_percent": {"type": "number"},
       "cat_percentile": {"type": "number"}, "mat_percentile": {"type": "number"}, "clat_score": {"type": "number"}})
def get_scholarship_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    _profile_from_args(s, a)
    cid = resolve_course(a.get("course")) if a.get("course") else s.focus_course
    return {"ok": True, **finance.scholarships_for(s.profile.known(), cid)}


# ---------------------------------------------------------------- university tools
@tool("get_campus_information", "Verified campus, location, safety and student-life facts.")
def get_campus_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "items": _kb("campus") + _kb("university")[:3], "contacts": _kb("contact")}


@tool("get_hostel_information", "Verified hostel and food facts; hostel fees are not officially published.")
def get_hostel_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "items": _kb("hostel")}


@tool("get_transport_information", "Transport availability. Official routes are not published; returns what is known.", {"location": {"type": "string"}})
def get_transport_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    if a.get("location"):
        s.profile.location = a["location"]
    return {"ok": True, "items": _kb("transport") + [x for x in _kb("campus") if "Barasat" in x["info"]], "location_asked": a.get("location")}


@tool("get_placement_information", "Placement information with verification status. Never present unverified numbers as fact.", COURSE_PARAM)
def get_placement_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course")) if a.get("course") else s.focus_course
    return {"ok": True, "items": _kb("placement"), "course_careers": COURSE_BY_ID[cid]["career_paths"] if cid else None,
            "rule": "No job or salary can be guaranteed; individual outcomes depend on skills, internships and effort."}


@tool("get_career_information", "Typical career paths and further study for a programme (general guidance).", COURSE_PARAM, ["course"])
def get_career_information(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    cid = resolve_course(a.get("course"))
    if not cid:
        return {"ok": False, "error": "Unknown programme"}
    c = COURSE_BY_ID[cid]
    return {"ok": True, "course": c["name"], "career_paths": c["career_paths"], "status": "general_guidance",
            "skills_tip": "Internships, projects and certifications during the degree matter as much as the degree name."}


# ---------------------------------------------------------------- student tools
@tool("update_student_profile", "Save facts the student shared (marks, subjects, interests, name...) so they are never asked again.",
      {**PROFILE_PARAMS, "name": {"type": "string"}, "interests": {"type": "array", "items": {"type": "string"}}, "career_goal": {"type": "string"},
       "location": {"type": "string"}, "gap_years": {"type": "number"}, "user_type": {"type": "string", "enum": ["student", "parent", "applicant", "existing_student", "other"]},
       "budget_amount": {"type": "number"}, "budget_period": {"type": "string"}, "concern": {"type": "string"}})
def update_student_profile(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    _profile_from_args(s, a)
    if a.get("concern") and a["concern"] not in s.profile.concerns:
        s.profile.concerns.append(a["concern"])
    persist_profile(s)
    return {"ok": True, "profile": s.profile.known()}


@tool("get_student_profile", "Everything already known about this student in this conversation. Check before asking a question.")
def get_student_profile(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "profile": s.profile.known(), "recommended_courses": s.recommended_courses,
            "eligibility_checks": s.eligibility_checks[-5:], "current_agent": s.current_agent}


def persist_profile(s: Session) -> None:
    store.upsert("student_profiles", {"id": s.id, "session_id": s.id, "profile": s.profile.known(),
                                      "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    p = s.profile
    if p.name or p.course_interest or s.recommended_courses:
        store.upsert("leads", {"id": s.id, "session_id": s.id, "name": p.name, "user_type": p.user_type, "qualification": p.qualification,
                               "marks_12": p.marks_12, "marks_ug": p.marks_ug, "interests": p.interests,
                               "courses": list(dict.fromkeys(p.course_interest + s.recommended_courses))[:8],
                               "stage": p.admission_stage, "channel": s.channel})


# ---------------------------------------------------------------- conversation tools
@tool("save_conversation", "Persist the transcript and state of this conversation.")
def save_conversation(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    store.upsert("conversations", {
        "id": s.id, "channel": s.channel, "vapi_call_id": s.vapi_call_id, "current_agent": s.current_agent, "status": s.status,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s.started_at)),
        "ended_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s.ended_at)) if s.ended_at else None,
        "transcript": s.transcript, "profile": s.profile.known(), "transferred": s.transfer is not None,
        "turns": len([m for m in s.transcript if m["role"] == "user"]), "courses": s.recommended_courses, "outcome": s.outcome})
    persist_profile(s)
    return {"ok": True}


@tool("save_call_summary", "Save the end-of-conversation summary and outcome.",
      {"summary": {"type": "string"}, "outcome": {"type": "string"}, "next_steps": {"type": "string"}})
def save_call_summary(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    summary = a.get("summary") or build_summary(s)
    s.outcome = a.get("outcome") or s.outcome or ("transferred_to_specialist" if s.transfer else "resolved_by_primary")
    store.upsert("conversation_summaries", {"id": s.id, "session_id": s.id, "summary": summary, "outcome": s.outcome,
                                            "next_steps": a.get("next_steps"), "resolved_by": "specialist" if s.transfer else "primary",
                                            "courses": s.recommended_courses, "eligibility": s.eligibility_checks[-5:],
                                            "duration_seconds": round((s.ended_at or time.time()) - s.started_at)})
    return {"ok": True, "summary": summary, "outcome": s.outcome}


def build_summary(s: Session) -> str:
    p = s.profile
    who = p.name or ("A parent" if p.user_type == "parent" else "A prospective student")
    bits = [f"{who} ({p.qualification or 'qualification not stated'}"
            + (f", {p.stream}" if p.stream else "") + (f", Class 12 {p.marks_12:g}%" if p.marks_12 else "")
            + (f", UG {p.marks_ug:g}%" if p.marks_ug else "") + ")."]
    if p.interests:
        bits.append("Interests: " + ", ".join(p.interests[:5]) + ".")
    if s.recommended_courses:
        bits.append("Programmes discussed: " + ", ".join(COURSE_BY_ID[c]["name"] for c in s.recommended_courses[:5] if c in COURSE_BY_ID) + ".")
    if s.eligibility_checks:
        bits.append("Eligibility: " + "; ".join(f"{COURSE_BY_ID[e['course_id']]['name']} → {elig.STATUS_LABEL[e['status']]}" for e in s.eligibility_checks[-3:] if e["course_id"] in COURSE_BY_ID) + ".")
    if p.concerns:
        bits.append("Concerns raised: " + ", ".join(dict.fromkeys(p.concerns)) + ".")
    if s.transfer:
        bits.append(f"Transferred to the Core Admissions specialist AI ({s.transfer['reason_code']}): {s.transfer['unresolved_issue']}.")
    else:
        bits.append("Resolved by the primary counsellor without transfer.")
    return " ".join(bits)


# ---------------------------------------------------------------- escalation and admissions-office case tools
@tool("evaluate_escalation", "Evaluate whether a request needs an official admissions-office case. This never transfers the conversation to another AI.", 
      {"issue": {"type": "string"}, "reason": {"type": "string"}})
def evaluate_escalation(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    if a.get("reason") == "explicit_request":
        s.specialist_requests += 1
    if a.get("reason") == "exceptional_admission_decision":
        s.exception_requests += 1
    if a.get("issue"):
        issue = a["issue"]
        s.unresolved[issue] = s.unresolved.get(issue, 0) + 1
    return {"ok": True, **escalation.evaluate(s, issue=a.get("issue"), reason=a.get("reason"))}


@tool("transfer_to_core_admissions_agent", "Legacy compatibility only. AI-to-AI transfers are disabled. Create an admissions-office case instead.", 
      {"reason_code": {"type": "string"}, "unresolved_issue": {"type": "string"}}, ["reason_code", "unresolved_issue"])
def transfer_to_core_admissions_agent(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": False, "transferred": False, "error": "AI-to-AI transfer is disabled. Use create_specialist_case to record an admissions-office request."}


@tool("save_transfer_event", "Legacy compatibility tool. No AI transfer events are created in single-assistant mode.")
def save_transfer_event(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "skipped": True, "note": "Single-assistant mode does not create agent-transfer events."}


@tool("get_handoff_context", "Return the current conversation context for an admissions-office case review.")
def get_handoff_context(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "student_profile": s.profile.known(),
            "recent_transcript": [f"{m['role']}: {m['text']}" for m in s.transcript[-12:]],
            "eligibility_checks": s.eligibility_checks[-5:], "courses_discussed": s.recommended_courses}


@tool("create_specialist_case", "Create a formal admissions-office review/callback case. This records a request; it does not contact staff or make an official decision.",
      {"case_type": {"type": "string"}, "details": {"type": "string"}, "contact_preference": {"type": "string"}}, ["case_type", "details"])
def create_specialist_case(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    case = {"case_id": "AU-" + s.id[:6].upper(), "type": a.get("case_type"),
            "details": a.get("details"), "contact": a.get("contact_preference"),
            "profile": s.profile.known(),
            "context": escalation.handoff_packet(s, a.get("case_type", "official_authority_required"), a.get("details", ""))}
    s.specialist_case = case
    store.insert("conversation_summaries", {
        "session_id": s.id,
        "summary": f"Admissions-office case {case['case_id']} ({case['type']}): {case['details']}",
        "outcome": "admissions_office_case_created",
        "resolved_by": "tara",
    })
    s.outcome = "admissions_office_case_created"
    return {"ok": True, "case_id": case["case_id"], "type": case["type"],
            "note": "Recorded for admissions-office review. This does not mean a staff member has been contacted or a decision has been made."}


@tool("analyze_message", "Run the decision engine on the student's latest message: intents, underlying concern, extracted facts, missing info and the decision tree to follow.",
      {"message": {"type": "string"}}, ["message"])
def analyze_message(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    from app.engine.counsellor import analyse  # local import to avoid cycle
    return {"ok": True, **analyse(s, a.get("message", ""))}


@tool("get_knowledge", "Search the verified knowledge base. Each item carries its verification status — say 'unverified' when it is.",
      {"query": {"type": "string"}, "category": {"type": "string"}})
def get_knowledge(s: Session, a: dict[str, Any]) -> dict[str, Any]:
    items = search_kb(a.get("category"), a.get("query"))
    return {"ok": True, "items": [{"info": x["information"], "status": x["verification_status"], "source": x["source_url"], "verified": x["last_verified"]} for x in items[:6]],
            "scholarship_policy_title": SCHOLARSHIP_POLICY["title"]}


# All registered backend tools are available to the single Tara assistant.
PRIMARY_TOOLS = list(TOOLS)
SPECIALIST_TOOLS: list[str] = []
