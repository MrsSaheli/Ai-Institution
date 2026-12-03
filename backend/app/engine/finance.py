"""Fee and scholarship calculations (Trees H, I, J). All arithmetic happens here, never in the LLM."""

from __future__ import annotations

from typing import Any

from app.knowledge.catalog import COURSE_BY_ID, COURSES
from app.knowledge.kb import SCHOLARSHIP_POLICY as SP

FEE_CAVEAT = ("These are the official 2026 fee-schedule figures (1st semester and whole-programme total). "
              "Hostel is extra, the page doesn't say whether one-time charges are included, and the 2027 intake fees may differ — confirm before paying.")


def inr(n: float | int | None) -> str:
    if n is None:
        return "not published"
    n = int(round(n))
    s = str(n)
    if len(s) <= 3:
        return "Rs " + s
    last3, rest = s[-3:], s[:-3]
    parts = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return "Rs " + ",".join(parts) + "," + last3


def fee_details(course_id: str) -> dict[str, Any]:
    c = COURSE_BY_ID.get(course_id)
    if not c:
        return {"ok": False, "error": "Unknown course"}
    if not c["fee_total"]:
        return {"ok": True, "course": c["name"], "published": False,
                "message": f"The official fee page doesn't list {c['name']}. Admissions (1800 419 7423) can give the current figure."}
    per_year = c["fee_total"] / c["duration_years"]
    later_sem = (c["fee_total"] - c["fee_first_sem"]) / max(1, c["duration_years"] * 2 - 1)
    return {
        "ok": True, "published": True, "course": c["name"], "duration_years": c["duration_years"],
        "first_semester": c["fee_first_sem"], "total": c["fee_total"], "average_per_year": round(per_year),
        "average_later_semester": round(later_sem),
        "display": {"first_semester": inr(c["fee_first_sem"]), "total": inr(c["fee_total"]), "average_per_year": inr(per_year)},
        "working": f"{inr(c['fee_total'])} ÷ {c['duration_years']:g} years ≈ {inr(per_year)} per year on average",
        "caveat": FEE_CAVEAT, "source": c["fee_source"], "fee_label": c["fee_year_label"],
    }


def _band(value: float, bands: list[tuple[float, int]], higher_is_better: bool = True) -> int | None:
    for threshold, pct in bands:
        if (higher_is_better and value >= threshold) or (not higher_is_better and value <= threshold):
            return pct
    return None


def scholarships_for(p: dict[str, Any], course_id: str | None) -> dict[str, Any]:
    c = COURSE_BY_ID.get(course_id) if course_id else None
    level = c["level"] if c else ("PG" if p.get("qualification") in ("graduate", "postgraduate") else "UG")
    first_sem = c["fee_first_sem"] if c else None
    options: list[dict[str, Any]] = []
    needs: list[str] = []
    if c and c["id"] in SP["no_scholarship_programmes"]:
        return {"course": c["name"], "options": [], "best": None, "needs": [],
                "message": "The 2026-27 policy states that M.Pharm has no scholarships.", "source": SP["source_url"]}
    is_mba = bool(c and c["id"].startswith("mba"))
    is_llm = bool(c and c["id"] == "llm")
    marks = p.get("marks_ug") if level in ("PG", "PG Diploma") else p.get("marks_12")
    if marks is None and p.get("cgpa") and level in ("PG",):
        needs.append("your graduation percentage (the policy uses marks/CGPA bands)")
    if is_mba or is_llm:
        if marks is not None:
            if marks >= 80:
                options.append({"name": "Merit scholarship (MBA/LL.M fixed amount)", "amount": SP["mba_fixed"]["merit_80_external"],
                                "detail": f"{marks:g}% ≥ 80%: Rs 30,000 for external students (Rs 40,000 for Adamas graduates), split across semesters 1 and 3"})
            elif marks >= 70:
                options.append({"name": "Merit scholarship (internal only)", "amount": None,
                                "detail": "70–79.99% earns Rs 25,000 only for Adamas's own graduates (internal students)."})
        else:
            needs.append("your graduation percentage")
    elif marks is not None:
        bands = SP["merit_pg"] if level in ("PG", "PG Diploma") else SP["merit_ug"]
        pct = _band(marks, bands)
        if pct:
            amt = round(first_sem * pct / 100) if first_sem else None
            options.append({"name": f"Merit/CGPA scholarship ({'PG' if level.startswith('PG') else 'UG'})", "percent": pct, "amount": amt,
                            "detail": f"{marks:g}% falls in the {pct}% band — {pct}% of the 1st-semester fee" + (f" ≈ {inr(amt)}" if amt else "")})
    else:
        needs.append("your qualifying-exam percentage")
    ent = p.get("entrance") or {}
    if "auat_percent" in ent:
        a = ent["auat_percent"]
        if is_mba:
            if a >= 85:
                options.append({"name": "AUAT scholarship (MBA)", "amount": 30000, "detail": f"AUAT {a:g}% ≥ 85%: Rs 30,000 (external) / Rs 40,000 (internal)"})
        else:
            pct = _band(a, SP["auat"])
            if pct:
                amt = round(first_sem * pct / 100) if first_sem else None
                options.append({"name": "AUAT scholarship", "percent": pct, "amount": amt,
                                "detail": f"AUAT {a:g}% → {pct}% (split 50/50 across semesters 1 and 3)" + (f"; ≈ {inr(amt)} if applied to the 1st-semester fee" if amt else "")})
    if c and c["id"].startswith("btech"):
        if "jee_main_rank" in ent:
            pct = _band(ent["jee_main_rank"], SP["jee_main"], higher_is_better=False)
            if pct:
                options.append({"name": "JEE Main 2026 rank scholarship", "percent": pct, "amount": None,
                                "detail": f"All-India rank {ent['jee_main_rank']:,.0f} → {pct}% (the policy doesn't state the fee base; admissions will confirm the exact amount)"})
        if "wbjee_rank" in ent:
            pct = _band(ent["wbjee_rank"], SP["wbjee"], higher_is_better=False)
            if pct:
                options.append({"name": "WBJEE 2026 rank scholarship", "percent": pct, "amount": None,
                                "detail": f"WBJEE rank {ent['wbjee_rank']:,.0f} → {pct}% (fee base to be confirmed; note the policy's rank bands overlap at 900 and 2,000)"})
    if is_mba:
        if "cat_percentile" in ent:
            pct = _band(ent["cat_percentile"], SP["cat"])
            if pct:
                amt = round(first_sem * pct / 100) if first_sem else None
                options.append({"name": "CAT scholarship", "percent": pct, "amount": amt, "detail": f"CAT {ent['cat_percentile']:g} percentile → {pct}% of the 1st-semester fee" + (f" ≈ {inr(amt)}" if amt else "")})
        if "mat_percentile" in ent:
            pct = _band(ent["mat_percentile"], SP["mat_cmat_atma"])
            if pct:
                options.append({"name": "MAT/CMAT/ATMA scholarship", "percent": pct, "amount": None, "detail": f"{ent['mat_percentile']:g} percentile → {pct}%"})
    if c and c["id"] in ("ballb", "bballb") and "clat_score" in ent:
        pct = _band(ent["clat_score"], SP["clat"])
        if pct:
            options.append({"name": "CLAT scholarship", "percent": pct, "amount": None, "detail": f"CLAT score {ent['clat_score']:g} → {pct}%"})

    def key(o: dict[str, Any]) -> float:
        return o.get("amount") or (o.get("percent", 0) * (first_sem or 1000) / 100)

    best = max(options, key=key) if options else None
    return {
        "course": c["name"] if c else None, "options": options, "best": best, "needs": needs,
        "rules": SP["common_rules"][:4], "other_schemes": SP["other"], "applies_to": SP["applies_to"],
        "source": SP["source_url"], "guarantee": "Scholarships are awarded by the university under its policy; I can show what you appear to qualify for, but I can't guarantee an award.",
    }


def cheaper_alternatives(course_id: str, max_items: int = 3) -> list[dict[str, Any]]:
    c = COURSE_BY_ID.get(course_id)
    if not c or not c["fee_total"]:
        return []
    tags = set(c["interest_tags"])
    alts = []
    for o in COURSES:
        if o["id"] == course_id or o["level"] != c["level"] or not o["fee_total"]:
            continue
        overlap = len(tags & set(o["interest_tags"]))
        if overlap >= 2 and o["fee_total"] < c["fee_total"] * 0.9:
            alts.append((overlap, -o["fee_total"], o))
    alts.sort(key=lambda x: (-x[0], x[1]))
    return [{"course_id": o["id"], "name": o["name"], "fee_total": o["fee_total"], "saving": c["fee_total"] - o["fee_total"],
             "display": f"{o['name']} — {inr(o['fee_total'])} total ({inr(c['fee_total'] - o['fee_total'])} less)"} for _, _, o in alts[:max_items]]
