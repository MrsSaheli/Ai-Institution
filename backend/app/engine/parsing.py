"""Deterministic extraction of facts from what a student or parent says.

The LLM in voice mode passes structured arguments to tools; this module lets the text-mode
decision engine (and the tests) do the same from free text. It is conservative: when a value
is ambiguous it is left out rather than guessed.
"""

from __future__ import annotations

import re
from typing import Any

from app.knowledge.catalog import COURSES

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "a": 1, "an": 1}

SUBJECT_PATTERNS: dict[str, str] = {
    "physics": r"\bphysics\b",
    "chemistry": r"\bchem(istry)?\b",
    "mathematics": r"\b(math(s|ematics)?|maths)\b",
    "biology": r"\b(bio(logy)?)\b(?!\s*tech)",
    "biotechnology": r"\bbio\s*-?tech(nology)?\b",
    "computer science": r"\b(computer science|comp(uter)? sc|\bcs\b(?!e))",
    "statistics": r"\bstat(s|istics)\b",
    "economics": r"\beco(nomics)?\b",
    "english": r"\benglish\b",
    "psychology": r"\bpsychology\b",
    "geography": r"\bgeography\b",
    "accountancy": r"\baccount(s|ancy|ing)\b",
    "business studies": r"\bbusiness studies\b",
    "history": r"\bhistory\b",
    "political science": r"\bpol(itical)? sc(ience)?\b",
    "sociology": r"\bsociology\b",
    "bengali": r"\bbengali\b",
    "environmental science": r"\b(environmental science|evs)\b",
    "informatics practices": r"\binformatics practices\b|\bip\b",
    "technical vocational": r"\b(technical vocational|vocational subject)\b",
    "vocational agriculture": r"\bvocational agri(culture)?\b",
}

STREAM_SUBJECTS = {
    "pcm": ["physics", "chemistry", "mathematics"],
    "pcb": ["physics", "chemistry", "biology"],
    "pcmb": ["physics", "chemistry", "mathematics", "biology"],
    "pcmc": ["physics", "chemistry", "mathematics", "computer science"],
}

NEGATION = r"(no|not|without|didn'?t|did not|never|haven'?t|don'?t|dont|didnt)"

STOP_NAMES = {
    "interested", "confused", "looking", "not", "a", "the", "from", "in", "very", "really", "worried", "planning",
    "parent", "student", "father", "mother", "applying", "here", "calling", "sure", "okay", "ok", "fine", "unable",
    "studying", "done", "just", "also", "still", "going", "thinking", "currently", "unhappy", "afraid", "eligible",
}


def _norm(text: str) -> str:
    t = text.lower()
    t = t.replace("’", "'").replace("b. tech", "btech").replace("b.tech", "btech").replace("b tech", "btech")
    t = t.replace("m.tech", "mtech").replace("b.sc", "bsc").replace("m.sc", "msc").replace("b.com", "bcom")
    t = t.replace("b.pharm", "bpharm").replace("d.pharm", "dpharm").replace("m.pharm", "mpharm").replace("ll.b", "llb").replace("ll.m", "llm")
    t = t.replace("b.a.", "ba ").replace("b.a ", "ba ").replace("m.a ", "ma ").replace("b.ed", "bed")
    t = t.replace("10+2", "class 12").replace("+2", "class 12").replace("12th", "class 12").replace("hs ", "class 12 ")
    return re.sub(r"\s+", " ", t)


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def extract_percentages(t: str) -> list[dict[str, Any]]:
    """Return marks found, each tagged with the qualification it most likely refers to."""
    out: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []
    for m in re.finditer(r"(\d{2,4}(?:\.\d+)?)\s*(?:/|out of)\s*(\d{2,4})", t):
        got, total = _num(m.group(1)), _num(m.group(2))
        if 0 < total and got <= total and total >= 50:
            out.append({"value": round(got * 100 / total, 2), "raw": m.group(0), "obtained": got, "total": total, "pos": m.start()})
            spans.append(m.span())
    for m in re.finditer(r"(\d{1,3}(?:\.\d+)?)\s*(%|percent|per cent|percentage)", t):
        if any(a <= m.start() < b for a, b in spans):
            continue
        # skip "scholarship of 25%" style values
        before = t[max(0, m.start() - 25): m.start()]
        if re.search(r"scholarship|discount|waiver|percentile|auat|cat |mat ", before):
            continue
        after = t[m.end(): m.end() + 22]
        if re.search(r"^\s*(short|less|below|more|away|off|higher|lower|extra|increase|hike|cut)", after) or re.search(r"(only|just|by|about)\s*$", before):
            continue
        v = _num(m.group(1))
        if 0 < v <= 100:
            out.append({"value": v, "raw": m.group(0), "pos": m.start()})
    for m in re.finditer(r"\b(?:got|scored|have|secured|marks? (?:is|are|of)|aggregate (?:is|of)?)\s*(\d{2}(?:\.\d+)?)\b(?!\s*(?:%|percent|/|out|lakh|years?|rank|percentile|k\b))", t):
        v = _num(m.group(1))
        if 33 <= v <= 100 and not any(abs(m.start() - o["pos"]) < 15 for o in out):
            out.append({"value": v, "raw": m.group(0), "pos": m.start(), "implicit": True})
    for o in out:
        window = t[max(0, o["pos"] - 45): o["pos"] + 25]
        before = t[max(0, o["pos"] - 40): o["pos"]]
        dm = re.search(r"\b(bsc|bcom|bca|btech|bba|llb|bpharm|ba|be|diploma|msc|mba)\b([a-z ]{0,20}?)\s*(with|of|-|:|scoring|aggregate)?\s*$", before)
        if dm:
            o["deg_before"] = (dm.group(1) + " " + dm.group(2).strip()).strip()
        completed = re.search(r"\b(have|completed|did|done|finished|hold|graduated(?: in)?|passed|got)( a| an| my)? (bsc|bcom|ba|bca|btech|bba|llb|bpharm|be|diploma|degree)\b[^%]{0,25}$", before)
        if completed or re.search(r"graduat|\bug\b|degree|diploma|college|semester|sgpa|cgpa|in (my )?(bsc|bcom|ba|bca|btech|bba|llb|bpharm|bsc [a-z]+)\b", window) and not re.search(r"class 12|12 ?th|board|higher secondary", window):
            o["level"] = "ug"
        else:
            o["level"] = "12"
        if re.search(r"\bin (physics|chemistry|maths?|mathematics|biology|english)\b", window):
            o["subject"] = re.search(r"\bin (physics|chemistry|maths?|mathematics|biology|english)\b", window).group(1)
            if o["subject"] in ("math", "maths"):
                o["subject"] = "mathematics"
    return out


def extract_subjects(t: str) -> tuple[list[str], list[str], str | None]:
    """Returns (has_subjects, missing_subjects, stream)."""
    has: set[str] = set()
    missing: set[str] = set()
    stream = None
    for key, subs in STREAM_SUBJECTS.items():
        if re.search(rf"\b{key}\b", t):
            has.update(subs)
            stream = "science"
    if re.search(r"\bscience (stream|background|side)\b|\bfrom science\b|\bstudied science\b|\bin science\b|\bscience student\b", t):
        stream = "science"
    if re.search(r"\bcommerce\b", t):
        stream = stream or "commerce"
    if re.search(r"\b(arts|humanities)\b", t):
        stream = stream or "arts"
    for subj, pat in SUBJECT_PATTERNS.items():
        for m in re.finditer(pat, t):
            pre = t[max(0, m.start() - 28): m.start()]
            if re.search(NEGATION + r"[\w\s']{0,18}$", pre):
                missing.add(subj)
            else:
                has.add(subj)
    has -= missing
    if stream is None and {"physics", "chemistry"} <= has:
        stream = "science"
    return sorted(has), sorted(missing), stream


def extract_qualification(t: str) -> tuple[str | None, str | None]:
    """Returns (highest_qualification, ug_degree text)."""
    ug_deg = None
    m = re.search(r"\b(bsc|bcom|bca|btech|ba|bba|bpharm|llb|be|bed|bsc hons|b\.?e)\b(?:\s+(?:in\s+)?([a-z ]{3,30}?))?(?=[,.;]| with| and| from| i | my|$)", t)
    if m and re.search(r"\b(completed|finished|done|graduat\w*|have an?|hold|passed|did|degree|my ug|final year|pursuing|i'?m an?|i am an?)\b", t):
        ug_deg = (m.group(1) + (" " + m.group(2).strip() if m.group(2) else "")).strip()
    if re.search(r"\b(completed|finished|done|hold|have)\b[\w\s]{0,15}\b(msc|mtech|mba|ma|mcom|mca|masters?)\b", t):
        return "postgraduate", ug_deg
    if re.search(r"\bdiploma\b", t) and re.search(r"\b(completed|finished|have|done|passed|did|polytechnic)\b", t):
        return "diploma", ug_deg
    if ug_deg or re.search(r"\b(graduate|graduated|graduation (?:done|completed)|completed (?:my )?graduation|after graduation|i have a degree|ug completed)\b", t):
        return "graduate", ug_deg
    if re.search(r"\bclass 12\b|\bhigher secondary\b|\bboards?\b|\bintermediate\b|\bisc\b|\bcbse\b|\bwbchse\b|\bpcm\b|\bpcb\b|\bpcmb\b|\bschool\b|\bcommerce\b|\bhumanities\b|\barts stream\b|\bafter 12\b", t):
        return "class12", ug_deg
    return None, ug_deg


def extract_entrance(t: str) -> dict[str, float]:
    out: dict[str, float] = {}
    pats = {
        "jee_main_rank": r"\bjee(?: main| mains)?\b[^0-9]{0,25}?(?:rank|air)?[^0-9]{0,10}(\d[\d,]{2,7})",
        "wbjee_rank": r"\bwbjee\b[^0-9]{0,25}?(\d[\d,]{1,6})",
        "cat_percentile": r"\bcat\b[^0-9]{0,20}(\d{1,2}(?:\.\d+)?)\s*(?:percentile|%ile|%)",
        "mat_percentile": r"\b(?:mat|cmat|atma)\b[^0-9]{0,20}(\d{1,2}(?:\.\d+)?)\s*(?:percentile|%ile|%)",
        "auat_percent": r"\bauat\b[^0-9]{0,20}(\d{1,3}(?:\.\d+)?)\s*(?:%|percent)?",
        "clat_score": r"\bclat\b[^0-9]{0,20}(\d{1,3}(?:\.\d+)?)",
        "gate_score": r"\bgate\b[^0-9]{0,20}(\d{1,4}(?:\.\d+)?)",
    }
    for key, pat in pats.items():
        m = re.search(pat, t)
        if m:
            if key == "jee_main_rank" and re.search(r"\bwbjee\b", t[max(0, m.start() - 2): m.start() + 6]):
                continue
            out[key] = _num(m.group(1))
    if "jee_main_rank" in out and "wbjee_rank" in out and out["jee_main_rank"] == out["wbjee_rank"]:
        del out["jee_main_rank"]
    return out


def extract_gap(t: str) -> float | None:
    m = re.search(r"(\d|one|two|three|four|five|a)\s*[- ]?\s*(?:year|yr)s?\s*(?:of\s*)?(?:gap|drop|break)", t)
    if m:
        g = m.group(1)
        return float(WORDNUM.get(g, g) if not g.isdigit() else g)
    m = re.search(r"gap (?:of )?(\d|one|two|three|four|five|a)\s*(?:year|yr)", t)
    if m:
        g = m.group(1)
        return float(g) if g.isdigit() else float(WORDNUM[g])
    if re.search(r"\bgap year\b|\btook a gap\b|\bdropped a year\b|\bdrop year\b", t):
        return 1.0
    return None


def extract_budget(t: str) -> dict[str, Any] | None:
    m = re.search(r"(?:budget|afford|spend|max(?:imum)?|within|under|upto|up to)[^0-9]{0,20}(\d+(?:\.\d+)?)\s*(lakh|lakhs|lac|l\b|k\b|thousand|crore)?\s*(per year|a year|yearly|annually|per annum|per semester|per sem|total|in total)?", t)
    if not m:
        return None
    v = _num(m.group(1))
    unit = (m.group(2) or "").strip()
    if unit in ("lakh", "lakhs", "lac", "l"):
        v *= 100000
    elif unit in ("k", "thousand"):
        v *= 1000
    elif unit == "crore":
        v *= 10000000
    elif v < 1000:
        return None
    period = m.group(3) or ""
    period = "year" if "year" in period or "annum" in period or "annual" in period else ("semester" if "sem" in period else "total")
    return {"amount": v, "period": period}


def extract_name(text: str) -> str | None:
    m = re.search(r"\b(?:my name is|name's|this is|i am|i'm)\s+([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)", text)
    if m:
        first = m.group(1).split()[0].lower()
        if first not in STOP_NAMES:
            return m.group(1)
    m = re.search(r"\bmy name is\s+([a-z]{3,})", text.lower())
    if m and m.group(1) not in STOP_NAMES:
        return m.group(1).capitalize()
    return None


def extract_user_type(t: str) -> str | None:
    if re.search(r"\bmy (son|daughter|child|kid|ward|nephew|niece|brother|sister)\b|\bi am (a |the )?(parent|father|mother|guardian)\b|\bas a parent\b|\bi'm (a |the )?(parent|father|mother)\b", t):
        return "parent"
    if re.search(r"\b(already applied|i applied|my application|application (number|id|status)|submitted my (form|application|documents))\b", t):
        return "applicant"
    if re.search(r"\b(i am|i'm) (a |an )?(current|existing) (student|adamas student)|\bstudying at adamas\b|\bmy semester\b", t):
        return "existing_student"
    return None


def extract_location(t: str) -> str | None:
    m = re.search(r"\b(?:i live in|i stay in|from|staying at|staying in|i'm in|i am in)\s+([a-z][a-z ]{2,25}?)(?=[,.?!]|\s+(?:and|is|do|can|will|area|so|but)\b|$)", t)
    if m:
        loc = m.group(1).strip()
        if loc not in {"science", "commerce", "arts", "a science background", "class 12", "school", "another university", "here", "home"} and not re.search(r"board|stream|background|university|college|school", loc):
            return loc.title()
    return None


EMOTION_PATTERNS = {
    "frustrated": r"\b(frustrat|annoy|fed up|useless|waste of time|ridiculous|not helpful|this is bad)\w*",
    "angry": r"\b(angry|furious|unacceptable|cheated|fraud|lied|scam|disgusting)\b",
    "anxious": r"\b(worried|anxious|scared|nervous|stress|tension|panic|afraid|deadline)\w*",
    "confused": r"\b(confused|don'?t know|no idea|not sure|unsure|lost|clueless|can'?t decide)\b",
    "sad": r"\b(sad|upset|depressed|hopeless|cry)\w*",
    "positive": r"\b(great|thanks|thank you|helpful|awesome|perfect|excellent|wonderful)\b",
}


def detect_emotion(t: str) -> str:
    for emo in ("angry", "frustrated", "sad", "anxious", "confused", "positive"):
        if re.search(EMOTION_PATTERNS[emo], t):
            return emo
    return "neutral"


def detect_urgency(t: str) -> str:
    if re.search(r"\b(today|tomorrow|urgent|asap|immediately|right now|last date|deadline|closing)\b", t):
        return "high"
    if re.search(r"\b(this week|soon|next week)\b", t):
        return "medium"
    return "normal"


# ---------- course mentions ----------
_ALIAS_INDEX: list[tuple[str, str]] = []
for _c in COURSES:
    for _a in [*_c["aliases"], _c["name"].lower()]:
        _ALIAS_INDEX.append((_norm(_a), _c["id"]))
_ALIAS_INDEX.sort(key=lambda x: -len(x[0]))

FAMILY_HINTS = {
    "btech": "btech-cse", "engineering": None, "mba": "mba", "law": "ballb", "llb": "ballb", "pharmacy": "bpharm",
    "bpharm": "bpharm", "bca": "bca", "bba": "bba", "bcom": "bcom", "mca": "mca", "bsc": None,
}


def extract_courses(t: str) -> list[str]:
    found: list[str] = []
    taken: list[tuple[int, int]] = []
    for alias, cid in _ALIAS_INDEX:
        if len(alias) < 2:
            continue
        for m in re.finditer(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", t):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in taken):
                continue
            pre = t[max(0, m.start() - 28): m.start()]
            post = t[m.end(): m.end() + 12]
            taken.append(m.span())
            if re.search(r"(graduate in|graduated in|completed|did|done|have an?|hold an?|finished|passed|i am an?|i'm an?|in my|studying|pursuing|currently in|year)( my)?\s*$", pre) or re.search(r"^\s*(graduate|degree holder)", post):
                continue
            if cid not in found:
                found.append(cid)
    specials = [f for f in found if f.startswith("btech-cse-") or f == "btech-robotics-ai"]
    if specials and "btech-cse" in found:
        found.remove("btech-cse")
    # "btech" alone (no specialisation) maps to the B.Tech family placeholder
    if re.search(r"\bbtech\b", t) and not any(f.startswith("btech") for f in found):
        found.append("btech-cse" if re.search(r"computer|software|coding|\bit\b", t) else "btech")
    return found


def _strip_course_names(t: str) -> str:
    out = t
    for alias, cid in _ALIAS_INDEX:
        if len(alias) >= 6 and (cid.startswith(("bsc-", "msc-", "ba-", "ma-", "btech-")) or " " in alias):
            out = re.sub(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", " ", out)
    return out


def extract_all(text: str) -> dict[str, Any]:
    t = _norm(text)
    has, missing, stream = extract_subjects(_strip_course_names(t))
    qual, ug_deg = extract_qualification(t)
    return {
        "norm": t,
        "marks": extract_percentages(t),
        "cgpa": (_num(m.group(1)) if (m := re.search(r"\b(?:cgpa|sgpa|gpa)\s*(?:of|is)?\s*(\d(?:\.\d+)?)\b", t)) else None),
        "subjects": has,
        "missing_subjects": missing,
        "stream": stream,
        "qualification": qual,
        "ug_degree": ug_deg,
        "entrance": extract_entrance(t),
        "gap_years": extract_gap(t),
        "budget": extract_budget(t),
        "name": extract_name(text),
        "user_type": extract_user_type(t),
        "location": extract_location(t),
        "emotion": detect_emotion(t),
        "urgency": detect_urgency(t),
        "courses": extract_courses(t),
        "open_schooling": bool(re.search(r"\b(nios|open school(ing)?)\b", t)),
        "failed_subject": bool(re.search(r"\b(failed|fail|backlog|compartment|supplementary)\b", t)),
    }
