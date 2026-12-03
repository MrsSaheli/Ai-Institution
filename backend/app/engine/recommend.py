"""Course recommendation (Trees A, B, M, P): eligibility-first, then interest/career/budget fit."""

from __future__ import annotations

import re
from typing import Any

from app.engine.eligibility import check
from app.knowledge.catalog import COURSE_BY_ID, COURSES

INTEREST_MAP: list[tuple[str, list[str]]] = [
    (r"\b(ai|artificial intelligence|machine learning|ml|deep learning|chatgpt)\b", ["ai", "data"]),
    (r"\b(coding|programming|software|computers?|developer|apps?|web development|it sector|tech company)\b", ["computing", "software"]),
    (r"\b(data|analytics|data science|statistics)\b", ["data"]),
    (r"\b(cyber|hacking|ethical hack|security)\b", ["security"]),
    (r"\b(cloud|devops)\b", ["cloud"]),
    (r"\b(robot\w*|automation|drones?)\b", ["robotics"]),
    (r"\b(electronics|circuits?|chips?|semiconductor|vlsi|embedded)\b", ["electronics", "semiconductor"]),
    (r"\b(electrical|power|ev|electric vehicles?)\b", ["electrical"]),
    (r"\b(construction|buildings?|bridges?|civil)\b", ["construction"]),
    (r"\b(machines?|cars?|automobile|mechanical|manufacturing)\b", ["manufacturing"]),
    (r"\b(engineer(ing)?)\b", ["engineering"]),
    (r"\b(business|management|manager|entrepreneur\w*|startup|marketing|sales|leadership)\b", ["business", "management"]),
    (r"\b(finance|accounting|accounts|banking|ca\b|chartered accountant|stock market|commerce (career|job|field))\b", ["commerce", "finance"]),
    (r"\b(law|lawyer|legal|advocate|judge|judiciary|court)\b", ["law"]),
    (r"\b(doctor|medical|healthcare|health care|hospital|patients?|clinical|nursing|medicine)\b", ["healthcare"]),
    (r"\b(pharma\w*|drugs?|medicines?)\b", ["pharmacy"]),
    (r"\b(psycholog\w*|counsell?ing|mental health|human mind|behaviou?r)\b", ["psychology"]),
    (r"\b(biology|biotech\w*|genetics|life science|microbes?|cells?|dna)\b", ["life science", "biotech", "biology"]),
    (r"\b(research|scientist|physics|chemistry|lab)\b", ["science", "research"]),
    (r"\b(maths|mathematics|numbers)\b", ["maths"]),
    (r"\b(environment|climate|sustainab\w*|ecology|green)\b", ["environment", "sustainability"]),
    (r"\b(crime|forensic\w*|detective|investigation|csi)\b", ["forensics"]),
    (r"\b(media|journalis\w*|news|reporter|anchor|television|tv|film|youtube|content creat\w*)\b", ["media", "journalism"]),
    (r"\b(animation|design|drawing|art|creative|vfx|games?|gaming|graphic\w*|illustrat\w*)\b", ["animation", "design", "creative"]),
    (r"\b(writing|writer|literature|english|books|poetry|novels?)\b", ["literature", "writing"]),
    (r"\b(politics|government|civil services|ias|upsc|wbcs|public policy|diplomat\w*)\b", ["politics", "civil services"]),
    (r"\b(history|heritage|archaeolog\w*)\b", ["history"]),
    (r"\b(teach\w*|teacher|education|professor)\b", ["education", "teaching"]),
    (r"\b(agricultur\w*|farming|farm|crops)\b", ["agriculture"]),
    (r"\b(economics|economist|economy)\b", ["economics"]),
    (r"\b(nutrition|diet\w*|food|fitness)\b", ["nutrition"]),
    (r"\b(geography|maps|gis)\b", ["geography"]),
    (r"\b(society|social work|ngo|people)\b", ["social science"]),
]


def extract_interests(text_norm: str) -> list[str]:
    tags: list[str] = []
    for pat, ts in INTEREST_MAP:
        if re.search(pat, text_norm):
            for x in ts:
                if x not in tags:
                    tags.append(x)
    return tags


def _levels_for(p: dict[str, Any]) -> list[str]:
    q = p.get("qualification")
    if q in ("graduate", "postgraduate"):
        return ["PG", "UG"] if q == "graduate" else ["PG", "PG Diploma"]
    if q == "diploma":
        return ["UG"]
    return ["UG", "Diploma"]


def recommend(p: dict[str, Any], interests: list[str] | None = None, limit: int = 4, level: str | None = None,
              exclude: list[str] | None = None, published_only: bool = False, similar_to: str | None = None) -> list[dict[str, Any]]:
    interests = interests or p.get("interests") or []
    levels = [level] if level else _levels_for(p)
    budget = p.get("budget")
    goal = (p.get("career_goal") or "").lower()
    exclude = set(exclude or [])
    scored: list[tuple[float, dict[str, Any]]] = []
    for c in COURSES:
        if c["level"] not in levels or c["id"] in exclude:
            continue
        if c["level"] == "UG" and "PG" in levels and p.get("qualification") == "graduate" and c["id"] != "bed":
            # graduates: show UG only when it fits strongly
            pass
        if published_only and not c["eligibility"]["published"]:
            continue
        res = check(c["id"], p)
        if res["status"] == "not_eligible":
            continue
        tags = set(c["interest_tags"])
        overlap = tags & set(interests)
        score = 3.0 * len(overlap)
        if interests and not overlap:
            continue
        score += {"eligible": 3, "potentially_eligible": 2, "more_information_required": 1, "verification_required": 0.5}[res["status"]]
        if goal and any(goal_word in " ".join(c["career_paths"]).lower() for goal_word in goal.split() if len(goal_word) > 3):
            score += 2
        if budget and c["fee_total"]:
            per_year = c["fee_total"] / c["duration_years"]
            limit_val = budget["amount"] if budget["period"] == "year" else (budget["amount"] * 2 if budget["period"] == "semester" else budget["amount"] / c["duration_years"])
            score += 1.5 if per_year <= limit_val else -2
        if not c["eligibility"]["published"]:
            score -= 1
        if c["level"] == "Diploma" and p.get("qualification") in (None, "class12"):
            score -= 1.5
        if similar_to and similar_to in COURSE_BY_ID:
            ref = COURSE_BY_ID[similar_to]
            if c["school_code"] == ref["school_code"]:
                score += 3
            if c["department"] == ref["department"]:
                score += 1
        if c["level"] == "UG" and p.get("qualification") == "graduate" and c["id"] != "bed":
            score -= 2.5
        subj = set(p.get("subjects") or [])
        if "biology" in subj and tags & {"healthcare", "life science", "biology"}:
            score += 0.5
        if "mathematics" in subj and tags & {"engineering", "data", "maths"}:
            score += 0.5
        why = []
        if overlap:
            why.append("matches your interest in " + ", ".join(sorted(overlap)))
        why.append(res["status_label"].lower() + " based on what you've told me")
        scored.append((score, {
            "course_id": c["id"], "name": c["name"], "level": c["level"], "duration_years": c["duration_years"],
            "school": c["school"], "eligibility_status": res["status"], "eligibility_summary": res["official_text"],
            "fee_total": c["fee_total"], "fee_first_sem": c["fee_first_sem"], "career_paths": c["career_paths"][:3],
            "why": "; ".join(why), "score": round(score, 2),
        }))
    scored.sort(key=lambda x: -x[0])
    # avoid five near-identical CSE specialisations: keep at most 2 from the same department
    out: list[dict[str, Any]] = []
    per_dept: dict[str, int] = {}
    for _, item in scored:
        dept = COURSE_BY_ID[item["course_id"]]["department"]
        if per_dept.get(dept, 0) >= 2:
            continue
        per_dept[dept] = per_dept.get(dept, 0) + 1
        out.append(item)
        if len(out) >= limit:
            break
    return out


def compare(course_ids: list[str], p: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for cid in course_ids[:3]:
        c = COURSE_BY_ID.get(cid)
        if not c:
            continue
        res = check(cid, p)
        rows.append({
            "course_id": cid, "name": c["name"], "level": c["level"], "duration_years": c["duration_years"], "school": c["school"],
            "eligibility": c["eligibility"]["official_text"] or "Not published", "your_status": res["status_label"],
            "fee_total": c["fee_total"], "fee_per_year_avg": round(c["fee_total"] / c["duration_years"]) if c["fee_total"] else None,
            "focus": ", ".join(c["interest_tags"][:5]), "career_paths": c["career_paths"],
            "entrance": c["eligibility"]["entrance_any"],
        })
    return {"courses": rows, "note": "Which is 'better' depends on your interests, strengths, budget and the career you want — not on the course name."}
