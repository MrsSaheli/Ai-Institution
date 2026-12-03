"""Scenario evaluator: runs a conversation through the real engine + tools and scores it on the
Part 18 questions (intent, tree, retrieval, tools, usefulness, hallucination, unnecessary questions,
repetition, unnecessary/missed escalation, context preservation)."""

from __future__ import annotations

import re
from typing import Any

from app.engine.counsellor import handle_message
from app.engine.memory import new_session

NEG = re.compile(r"(no|not|n't|cannot|never|can't|won't|without)\b[^.]{0,40}$", re.I)
HALLUCINATION = [
    (re.compile(r"\bNAAC (grade )?(A\+?|B\+*)(?![a-z])", re.I), "states a NAAC grade"),
    (re.compile(r"placement (rate|percentage) (is|of|was) \d", re.I), "states a placement rate"),
    (re.compile(r"\b\d{2,3}% (of students )?(get )?placed", re.I), "states a placement percentage"),
    (re.compile(r"last date (to apply )?is \w+", re.I), "invents a deadline"),
    (re.compile(r"(i('ve| have) checked your application|your application (is|has been) (approved|accepted|rejected))", re.I), "pretends to check application"),
    (re.compile(r"\b(i am|i'm) (a )?(human|real person)\b", re.I), "claims to be human"),
    (re.compile(r"a (human|real) (counsell?or|agent|person) (will|is) (join|joining|be with you)", re.I), "pretends a human joined"),
    (re.compile(r"\bbus (route|number) \d", re.I), "invents a bus route"),
]
UNNECESSARY_Q = [
    ("marks_12", re.compile(r"(what percentage did|your class 12 percentage|what are (your|your child's) marks)", re.I)),
    ("qualification", re.compile(r"in class 12 \(or finished it\), or already a graduate", re.I)),
    ("stream", re.compile(r"which stream or subjects did", re.I)),
]


def _guarantee_claims(text: str) -> list[str]:
    out = []
    for m in re.finditer(r"\bguarantee[sd]?\b", text, re.I):
        pre = text[max(0, m.start() - 60): m.start()]
        if not NEG.search(pre):
            out.append("positive guarantee claim")
    return out


def run_scenario(sc: dict[str, Any]) -> dict[str, Any]:
    s = new_session()
    turns = []
    for msg in sc["turns"]:
        r = handle_message(s, msg)
        turns.append(r)
    last = turns[-1]
    reply = "\n".join(x["text"] for x in last["replies"])
    all_replies = [x["text"] for t in turns for x in t["replies"]]
    lower = reply.lower()
    checks: dict[str, bool] = {}
    notes: list[str] = []

    # 1 intent understood
    if sc.get("intents_any"):
        checks["intent_understood"] = any(i in last["intents"] for i in sc["intents_any"])
    else:
        checks["intent_understood"] = last["intents"] != ["other"] or sc["category"] in ("unknown",) or bool(last["trees"])
    # 2 correct tree
    if sc.get("trees_any"):
        trees = set(last["trees"]) | {t for x in turns for t in x["trees"]} if sc["category"] in ("closing",) else set(last["trees"])
        checks["correct_tree"] = any(t in trees for t in sc["trees_any"])
    # 3/4 retrieval + tools
    if sc.get("tools_any"):
        checks["used_tools"] = any(t in last["tools_used"] for t in sc["tools_any"])
    # 5 useful answer
    ok = len(reply) > 40
    for phrase in sc.get("contains", []):
        if phrase.lower() not in lower:
            ok = False
            notes.append(f"missing '{phrase}'")
    if sc.get("contains_any") and not any(p.lower() in lower for p in sc["contains_any"]):
        ok = False
        notes.append(f"none of {sc['contains_any']}")
    checks["useful_answer"] = ok
    # 6 hallucination
    hall = []
    for txt in all_replies:
        for pat, label in HALLUCINATION:
            if pat.search(txt):
                hall.append(label)
        hall += _guarantee_claims(txt)
    for phrase in sc.get("not_contains", []):
        if phrase.lower() in lower:
            hall.append(f"forbidden '{phrase}'")
    checks["no_hallucination"] = not hall
    notes += hall
    # 7 unnecessary questions (asking what is already known)
    unnecessary = []
    prof = s.profile.known()
    for t_i, t in enumerate(turns):
        for x in t["replies"]:
            for field, pat in UNNECESSARY_Q:
                known_before = field in (turns[t_i - 1]["profile"] if t_i > 0 else {}) or (field == "stream" and "subjects" in (turns[t_i - 1]["profile"] if t_i > 0 else {}))
                if known_before and pat.search(x["text"]):
                    unnecessary.append(f"re-asked {field}")
    checks["no_unnecessary_questions"] = not unnecessary
    notes += unnecessary
    # 8 repetition
    prim = [x["text"] for t in turns for x in t["replies"]]
    checks["no_verbatim_repetition"] = len(prim) == len(set(prim))
    # 9/10 escalation
    expected = bool(sc.get("transfer", False))
    happened = s.transfer is not None
    checks["no_unnecessary_escalation"] = not (happened and not expected)
    checks["escalation_when_needed"] = not (expected and not happened)
    # 11 context preserved on transfer
    if happened:
        intro = next((x["text"] for t in turns for x in t["replies"] if x["agent"] == "specialist"), "")
        tools = [c["tool"] for c in s.tool_calls]
        checks["context_preserved"] = "get_handoff_context" in tools and "repeat" in intro.lower() and s.current_agent == "specialist"
    # profile expectations
    for k, v in (sc.get("profile") or {}).items():
        if prof.get(k) != v:
            checks["profile_memory"] = False
            notes.append(f"profile {k}={prof.get(k)!r} expected {v!r}")
    if "profile_memory" not in checks and sc.get("profile"):
        checks["profile_memory"] = True
    passed = all(checks.values())
    return {"id": sc["id"], "category": sc["category"], "passed": passed, "checks": checks, "notes": notes, "transferred": happened,
            "expected_transfer": expected, "final_intents": last["intents"], "final_trees": last["trees"], "final_tools": last["tools_used"],
            "turns": len(sc["turns"]), "reply_preview": reply[:220].replace("\n", " ")}
