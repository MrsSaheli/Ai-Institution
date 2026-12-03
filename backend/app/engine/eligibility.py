"""Eligibility engine (Trees C, D, E, F, G). Deterministic: the LLM never decides eligibility."""

from __future__ import annotations

from typing import Any

from app.knowledge.catalog import COURSE_BY_ID, LATERAL_ENTRY

ENTRANCE_KEYS = {"CAT": "cat_percentile", "MAT": "mat_percentile", "XAT": "xat_percentile", "AUAT": "auat_percent",
                 "CLAT": "clat_score", "GATE": "gate_score"}

STATUS_ORDER = ["eligible", "potentially_eligible", "more_information_required", "verification_required", "not_eligible"]
STATUS_LABEL = {
    "eligible": "Eligible",
    "potentially_eligible": "Potentially eligible",
    "more_information_required": "More information required",
    "verification_required": "Official verification required",
    "not_eligible": "Not eligible on the published criteria",
}


def percentage(obtained: float, total: float) -> dict[str, Any]:
    if total <= 0 or obtained < 0 or obtained > total:
        return {"ok": False, "error": "Marks obtained must be between 0 and the total."}
    pct = round(obtained * 100.0 / total, 2)
    return {"ok": True, "percentage": pct, "working": f"{obtained:g} ÷ {total:g} × 100 = {pct:g}%"}


def _option_ok(opt: dict[str, Any], subjects: set[str], stream: str | None) -> bool | None:
    """True = satisfied, False = definitely not, None = cannot tell."""
    if "stream" in opt and "groups" not in opt and "min_count" not in opt:
        if stream is None:
            return True if subjects & {"physics", "chemistry", "biology"} else None
        return stream == opt["stream"]
    if "min_count" in opt:
        n = len(subjects & set(opt["from"]))
        return True if n >= opt["min_count"] else (None if not subjects else False)
    groups = opt.get("groups", [])
    if all(subjects & set(g) for g in groups):
        return True
    return False


def _subjects_definitive(p: dict[str, Any]) -> bool:
    subj = set(p.get("subjects") or [])
    return bool(p.get("missing_subjects")) or p.get("stream") in ("commerce", "arts") or len(subj) >= 3


def check(course_id: str, p: dict[str, Any]) -> dict[str, Any]:
    course = COURSE_BY_ID.get(course_id)
    if course is None:
        return {"course_id": course_id, "status": "more_information_required", "error": "Unknown course id"}
    e = course["eligibility"]
    satisfied: list[str] = []
    missing: list[str] = []
    needs: list[str] = []
    conditions: list[str] = []
    notes: list[str] = []
    hard_fail = False
    soft_fail = False   # fails an interpreted (ambiguous) rule
    base = {
        "course_id": course_id, "course_name": course["name"], "level": course["level"],
        "official_text": e["official_text"], "source": e["source"], "interpreted_rule": e["interpreted"],
    }
    if not e["published"]:
        return {**base, "status": "verification_required", "satisfied": [], "missing": [], "needs": [],
                "conditions": [], "notes": [course.get("notes") or "Eligibility for this programme is not published in the official eligibility table."],
                "status_label": STATUS_LABEL["verification_required"]}

    qual = p.get("qualification")
    m12 = p.get("marks_12")
    mug = p.get("marks_ug")
    subjects = set(p.get("subjects") or [])
    stream = p.get("stream")

    if e["basis"] in ("ug", "pg"):
        if qual == "class12":
            hard_fail = True
            missing.append(f"{course['name']} is a postgraduate/after-graduation programme — it needs a completed bachelor's degree")
        elif qual is None and mug is None:
            needs.append("your bachelor's degree and its percentage")
        if e["min_12"] is not None:
            if m12 is None:
                conditions.append(f"at least {e['min_12']:g}% in Class 12 (please confirm your Class 12 marks)")
            elif m12 >= e["min_12"]:
                satisfied.append(f"Class 12: {m12:g}% meets the {e['min_12']:g}% minimum")
            else:
                hard_fail = True
                missing.append(f"Class 12: {m12:g}% is below the {e['min_12']:g}% minimum")
        ugreq = e.get("ug_requirement") or {}
        min_ug = e["min_ug"]
        deg = (p.get("ug_degree") or "").lower()
        if ugreq.get("engineering_min") and any(x in deg for x in ("btech", "b.tech", "be ", "engineering")):
            min_ug = ugreq["engineering_min"]
        if min_ug is not None and qual != "class12":
            if mug is None:
                needs.append("your graduation percentage")
            elif mug >= min_ug:
                satisfied.append(f"Graduation: {mug:g}% meets the {min_ug:g}% minimum")
            else:
                hard_fail = True
                missing.append(f"Graduation: {mug:g}% is below the {min_ug:g}% minimum")
        if ugreq and not ugreq.get("any_degree") and qual != "class12":
            kws = ugreq.get("keywords", [])
            if not deg:
                needs.append(f"your degree subject (needs: {ugreq.get('description')})")
            elif any(k in deg for k in kws):
                if ugreq.get("needs_math_or_cs") and not ({"mathematics", "computer science"} & subjects) and not any(x in deg for x in ("bca", "cse", "computer", "math", "btech", "it")):
                    conditions.append("Mathematics or Computer Science at Class 12 or graduation level (bridge courses may apply)")
                else:
                    satisfied.append(f"Degree background matches ({ugreq.get('description')})")
            else:
                if e["interpreted"]:
                    soft_fail = True
                    notes.append(f"The rule asks for '{ugreq.get('description')}'. Your degree ({deg}) may or may not be accepted as relevant — the admissions office decides.")
                else:
                    hard_fail = True
                    missing.append(f"Degree background: needs {ugreq.get('description')} (you have {deg})")
        elif ugreq.get("any_degree") and qual in ("graduate", "postgraduate"):
            satisfied.append("Any bachelor's degree is accepted")
    else:  # Class 12 basis
        if qual in ("graduate", "postgraduate"):
            notes.append("You're already a graduate; undergraduate programmes are still open to you if you meet the Class 12 criteria.")
        if e["min_12"] is not None:
            if m12 is None:
                needs.append("your Class 12 percentage")
            elif m12 >= e["min_12"]:
                satisfied.append(f"Class 12 aggregate: {m12:g}% meets the {e['min_12']:g}% minimum")
            else:
                hard_fail = True
                gap = round(e["min_12"] - m12, 2)
                missing.append(f"Class 12 aggregate: {m12:g}% is {gap:g} points below the {e['min_12']:g}% minimum")
                if gap <= 2:
                    notes.append("This is borderline, but the published minimum is a hard requirement and I can't promise an exception.")
        else:
            satisfied.append("A pass in the qualifying exam is required (no minimum percentage published)")
        opts = e["subject_options"]
        if any(["english"] in o.get("groups", []) for o in opts) and "english" not in subjects and "english" not in (p.get("missing_subjects") or []):
            conditions.append("English as a Class 12 subject")
            opts = [{**o, "groups": [g for g in o.get("groups", []) if g != ["english"]]} if "groups" in o else o for o in opts]
        if opts:
            results = [_option_ok(o, subjects, stream) for o in opts]
            desc = " OR ".join(
                ("science stream" if "stream" in o and "groups" not in o else
                 f"any {o['min_count']} of {', '.join(o['from'])}" if "min_count" in o else
                 " + ".join("/".join(g) for g in o["groups"])) for o in opts)
            explicit_missing = set(p.get("missing_subjects") or [])
            impossible = [any(set(g) <= explicit_missing for g in o.get("groups", [])) for o in opts]
            if explicit_missing and all(impossible) and not any(r is True for r in results):
                if e["interpreted"]:
                    soft_fail = True
                    notes.append(f"You said you didn't take {', '.join(sorted(explicit_missing))}; the rule reads '{e['official_text']}', so admissions must confirm.")
                else:
                    hard_fail = True
                    missing.append(f"Subjects: requires {desc} — you didn't take {', '.join(sorted(explicit_missing))}")
            elif any(r is True for r in results):
                satisfied.append(f"Subjects: your subjects fit the requirement ({desc})")
            elif not subjects and stream is None:
                needs.append(f"your Class 12 subjects (needs {desc})")
            elif not _subjects_definitive(p) and not any(r is False for r in results if r is not None):
                needs.append(f"your full list of Class 12 subjects (needs {desc})")
            elif stream == "science" and not subjects:
                needs.append(f"which science subjects you took (needs {desc})")
            else:
                if e["interpreted"]:
                    soft_fail = True
                    notes.append(f"Official text says '{e['official_text']}'. I read 'respective subjects' as {desc}; your combination doesn't clearly match, so the admissions office must confirm.")
                elif not _subjects_definitive(p):
                    needs.append(f"your full list of Class 12 subjects (needs {desc})")
                else:
                    hard_fail = True
                    missing.append(f"Subjects: requires {desc}")
        if e["min_subject_pct"]:
            sm = p.get("subject_marks") or {}
            relevant = {k: v for k, v in sm.items() if k in ("physics", "mathematics", "chemistry", "biology", "biotechnology")}
            low = {k: v for k, v in relevant.items() if v < e["min_subject_pct"]}
            if low:
                hard_fail = True
                missing.append("Subject marks below " + f"{e['min_subject_pct']:g}%: " + ", ".join(f"{k} {v:g}%" for k, v in low.items()))
            elif relevant:
                satisfied.append(f"Subject marks meet the {e['min_subject_pct']:g}% per-subject minimum")
            else:
                conditions.append(f"at least {e['min_subject_pct']:g}% in each of the required subjects")
        if "open_schooling" in e["excluded"] and p.get("open_schooling"):
            hard_fail = True
            missing.append("Open-schooling (NIOS) Class 12 is not accepted for this programme")

    if e["entrance_any"]:
        ent = p.get("entrance") or {}
        have = [x for x in e["entrance_any"] if ENTRANCE_KEYS.get(x) in ent]
        if have:
            satisfied.append(f"Entrance: you have {', '.join(have)}")
        else:
            conditions.append(f"qualify one of: {', '.join(e['entrance_any'])} (AUAT is Adamas's own test)")

    if p.get("failed_subject"):
        notes.append("You mentioned a failed/compartment subject: eligibility is judged on your final passed result, so the criteria apply once you've cleared it.")
    if p.get("gap_years"):
        notes.append(f"Your {p['gap_years']:g}-year gap is not listed as a disqualifying criterion in the official table; a gap affidavit is commonly requested.")
    if e["interpreted"] and not soft_fail and not hard_fail:
        notes.append("Part of this rule is worded ambiguously on the official page, so please treat this as provisional until admissions confirms.")

    if hard_fail:
        status = "not_eligible"
    elif soft_fail:
        status = "verification_required"
    elif needs:
        status = "more_information_required"
    elif conditions or (e["interpreted"] and satisfied):
        status = "potentially_eligible"
    else:
        status = "eligible"
    return {**base, "status": status, "status_label": STATUS_LABEL[status], "satisfied": satisfied, "missing": missing,
            "needs": needs, "conditions": conditions, "notes": notes}


def lateral_entry_check(p: dict[str, Any]) -> dict[str, Any]:
    qual = p.get("qualification")
    marks = p.get("marks_ug") if p.get("marks_ug") is not None else p.get("diploma_marks")
    cgpa = p.get("cgpa")
    deg = (p.get("ug_degree") or "").lower()
    out = {"rules": LATERAL_ENTRY["btech"], "source": LATERAL_ENTRY["source"]}
    route = None
    if qual == "diploma":
        route = "Diploma in Engineering (relevant branch)"
    elif qual == "graduate" and "bsc" in deg:
        route = "B.Sc with Mathematics" if ("math" in deg or "mathematics" in (p.get("subjects") or [])) else None
        if route is None:
            out.update(status="more_information_required", needs=["whether Mathematics was a subject in your B.Sc"])
            return out
    if route is None:
        out.update(status="more_information_required", needs=["whether you hold an engineering diploma or a B.Sc with Mathematics"])
        return out
    if marks is None and cgpa is None:
        out.update(status="more_information_required", route=route, needs=["your diploma/B.Sc aggregate percentage or CGPA"])
        return out
    ok = (marks is not None and marks >= 50) or (cgpa is not None and cgpa >= 5.0)
    out.update(route=route, status="potentially_eligible" if ok else "not_eligible",
               detail=(f"{'%g%%' % marks if marks is not None else 'CGPA %g' % cgpa} {'meets' if ok else 'is below'} the 50% / CGPA 5.0 minimum."),
               conditions=["merit-based selection", "seats limited to 10% of intake", "branch must be relevant to your diploma", "bridge courses may be prescribed"])
    return out
