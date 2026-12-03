"""Primary AI Admission Counsellor — decision engine (Parts 5-11).

Per message:  understand -> check context -> classify (multi-intent) -> find the underlying concern
-> pick decision tree(s) -> retrieve / calculate with tools -> answer -> ask ONE useful next question.
Escalation is evaluated only when a handler raises a *genuine* escalation signal.

This engine powers the text demo and the tests without any API key. In voice mode the Vapi LLM
follows the same trees through its prompt and calls the same tools (and can call analyze_message).
"""

from __future__ import annotations

import difflib
import re
from typing import Any, Callable

from app.engine import escalation
from app.engine.eligibility import STATUS_LABEL
from app.engine.finance import inr
from app.engine.intents import classify
from app.engine.memory import Session
from app.engine.parsing import extract_all
from app.engine.recommend import extract_interests
from app.knowledge.catalog import COURSE_BY_ID, COURSES, LATERAL_ENTRY
from app.knowledge.kb import KNOWLEDGE, search_kb
from app.tools import registry as T

AGENT_NAME = "Tara"
TRANSFER_LINE = ("Based on your situation, I want to make sure you receive the most accurate guidance. "
                 "I'll record this for admissions-office review if an official decision is required.")

INTENT_TO_TREE = {
    "course_discovery": "A_course_discovery", "course_recommendation": "B_course_recommendation", "eligibility": "C_eligibility",
    "subject_combination": "D_subject_combination", "marks_calculation": "E_marks", "gap_year": "F_gap_year",
    "lateral_entry": "G_lateral_entry", "migration": "G_transfer", "fees": "H_fees", "financial_concern": "I_financial_objection",
    "scholarships": "J_scholarships", "placement": "K_placement", "career": "L_career", "course_comparison": "M_course_comparison",
    "university_comparison": "N_university_comparison", "parent_concern": "O_parent", "student_confusion": "P_confusion",
    "not_interested": "Q_not_interested", "admission_process": "R_admission_process", "application_process": "R_admission_process",
    "existing_application": "S_application_status", "admission_status": "S_application_status", "documentation": "T_documents",
    "hostel": "U_hostel", "campus": "V_campus", "transportation": "W_transport", "complaint": "X_complaint", "other": "Z_unknown",
}


# ------------------------------------------------------------------------------ analysis
def _merge_facts(s: Session, f: dict[str, Any]) -> None:
    p = s.profile
    if f["name"] and not p.name:
        p.name = f["name"]
    if f["user_type"] and (p.user_type == "student" or f["user_type"] == "parent"):
        p.user_type = f["user_type"]
    if f["qualification"]:
        order = ["class12", "diploma", "graduate", "postgraduate"]
        if p.qualification is None or order.index(f["qualification"]) > order.index(p.qualification):
            p.qualification = f["qualification"]
    if f["ug_degree"]:
        p.ug_degree = f["ug_degree"]
    if f["stream"] and (p.stream is None or f["stream"] == "science"):
        p.stream = f["stream"]
    if f["subjects"]:
        p.subjects = sorted(set(p.subjects) | set(f["subjects"]))
    if f["missing_subjects"]:
        p.missing_subjects = sorted(set(p.missing_subjects) | set(f["missing_subjects"]))
        p.subjects = [x for x in p.subjects if x not in f["missing_subjects"]]
    for m in f["marks"]:
        if m.get("subject"):
            p.subject_marks[m["subject"]] = m["value"]
            continue
        pg_interest = any(COURSE_BY_ID[c]["level"] in ("PG", "PG Diploma") or c == "bed" for c in f["courses"] if c in COURSE_BY_ID)
        if m["level"] == "ug" or (m.get("deg_before") and pg_interest):
            p.marks_ug = m["value"]
            if m.get("deg_before") and not p.ug_degree:
                p.ug_degree = m["deg_before"]
            if p.qualification in (None, "class12"):
                p.qualification = "graduate"
        else:
            p.marks_12 = m["value"]
    if f["cgpa"]:
        p.cgpa = f["cgpa"]
    if f["entrance"]:
        p.entrance.update(f["entrance"])
    if f["gap_years"]:
        p.gap_years = f["gap_years"]
    if f["budget"]:
        p.budget = f["budget"]
    if f["location"]:
        p.location = f["location"]
    if f["open_schooling"]:
        p.open_schooling = True
    if f["failed_subject"]:
        p.failed_subject = True
    if f["emotion"] != "neutral":
        p.emotional_state = f["emotion"]
    new_interests = extract_interests(f["norm"])
    for x in new_interests:
        if x not in p.interests:
            p.interests.append(x)
    m = re.search(r"\b(?:want to (?:be|become|work as)|dream (?:is|job is) (?:to be )?|career as|become an?)\s+(?:an?\s+)?([a-z ]{3,30}?)(?=[,.!?]|$| and| but| so)", f["norm"])
    if m:
        p.career_goal = m.group(1).strip()
    for cid in f["courses"]:
        if cid not in p.course_interest:
            p.course_interest.append(cid)
    if f["courses"]:
        s.focus_course = f["courses"][0]
    if p.qualification is None and (p.stream or p.subjects or p.marks_12):
        p.qualification = "class12"


def analyse(s: Session, text: str) -> dict[str, Any]:
    f = extract_all(text)
    _merge_facts(s, f)
    cls = classify(f["norm"], f)
    prev = [difflib.SequenceMatcher(None, f["norm"], extract_all(m)["norm"]).ratio() for m in s.user_messages()[:-1][-4:]]
    repeated = bool(prev) and max(prev) > 0.86 and len(f["norm"]) > 12
    missing = []
    p = s.profile
    if p.qualification is None:
        missing.append("qualification")
    if p.qualification == "class12" and not (p.stream or p.subjects):
        missing.append("stream_or_subjects")
    if p.marks_12 is None and p.qualification == "class12":
        missing.append("marks_12")
    if not p.interests and not p.course_interest:
        missing.append("interests")
    trees = [INTENT_TO_TREE[i] for i in cls["intents"] if i in INTENT_TO_TREE]
    return {"intents": cls["intents"], "underlying": cls["underlying"], "facts": {k: v for k, v in f.items() if k != "norm" and v not in (None, [], {}, False, "neutral", "normal")},
            "repeated": repeated, "missing_information": missing, "trees": trees or ["Z_unknown"], "user_type": p.user_type,
            "emotion": f["emotion"], "urgency": f["urgency"], "_norm": f["norm"], "_facts": f}


# ------------------------------------------------------------------------------ helpers
class Turn:
    def __init__(self, s: Session, a: dict[str, Any], agent: str = "primary"):
        self.s, self.a, self.agent = s, a, agent
        self.parts: list[str] = []
        self.questions: list[str] = []
        self.trees: list[str] = []
        self.escalate: dict[str, str] | None = None
        self.done: set[str] = set()
        self.executed: set[str] = set()

    def say(self, text: str) -> None:
        if text and text not in self.parts:
            self.parts.append(text)

    def ask(self, q: str | None) -> None:
        if q and q not in self.questions:
            self.questions.append(q)


def subject(s: Session) -> str:
    return "your child" if s.profile.user_type == "parent" else "you"


def subj_poss(s: Session) -> str:
    return "your child's" if s.profile.user_type == "parent" else "your"


def course_name(cid: str | None) -> str:
    return COURSE_BY_ID[cid]["name"] if cid and cid in COURSE_BY_ID else "B.Tech"


def current_course(s: Session, a: dict[str, Any]) -> str | None:
    found = a["_facts"]["courses"]
    if found:
        return found[0]
    if s.focus_course:
        return s.focus_course
    return None


def ask_qualification(s: Session) -> str:
    who = "Is your child" if s.profile.user_type == "parent" else "Are you"
    return f"{who} in Class 12 (or finished it), or already a graduate?"


# ------------------------------------------------------------------------------ handlers
def once(fn: Callable[[Turn], None]) -> Callable[[Turn], None]:
    """A handler runs at most once per turn, even when reached from several intents or nested calls."""
    def wrapper(t: Turn) -> None:
        if fn.__name__ in t.executed:
            return
        t.executed.add(fn.__name__)
        fn(t)
    wrapper.__name__ = fn.__name__
    return wrapper


def acknowledge(t: Turn) -> None:
    """Reflect newly shared facts back briefly, so the student knows they were heard."""
    f, p = t.a["_facts"], t.s.profile
    bits = []
    if f["qualification"] == "class12" or f["stream"] or f["subjects"]:
        fs = set(f["subjects"])
        sub = ("PCMB" if {"physics", "chemistry", "mathematics", "biology"} <= fs else "PCM" if {"physics", "chemistry", "mathematics"} <= fs
               else "PCB" if {"physics", "chemistry", "biology"} <= fs else ", ".join(x.title() for x in f["subjects"][:4]) if fs else (f["stream"] or ""))
        bits.append("Class 12" + (f" ({sub})" if sub else ""))
    if any(m["level"] == "12" and not m.get("subject") for m in f["marks"]) and p.marks_12:
        bits.append(f"{p.marks_12:g}%")
    if f["qualification"] == "graduate":
        bits.append("graduate" + (f" ({p.ug_degree})" if p.ug_degree else "") + (f", {p.marks_ug:g}%" if p.marks_ug else ""))
    if bits:
        t.say("Got it — " + ", ".join(bits) + ".")

@once
def h_greeting(t: Turn) -> None:
    t.say(f"Hello! I'm {AGENT_NAME}, the AI admission counsellor for Adamas University in Kolkata. I can help with courses, eligibility, fees, scholarships, careers, hostel and the admission process.")
    t.ask("What would you like help with today — and are you a student or a parent?")


@once
def h_closing(t: Turn) -> None:
    s = t.s
    T.run(s, "save_call_summary", {})
    s.status = "completed"
    nxt = []
    if s.recommended_courses:
        nxt.append("shortlist from: " + ", ".join(course_name(c) for c in s.recommended_courses[:3]))
    nxt.append("apply at admissions.adamasuniversity.ac.in or call 1800 419 7423")
    t.say(f"Thank you{', ' + s.profile.name if s.profile.name else ''}! Next steps: " + "; ".join(nxt) + ". I've saved a summary of our conversation. All the best!")
    t.trees.append("closing")


@once
def h_university_info(t: Turn) -> None:
    facts = [x for x in KNOWLEDGE if x["id"] in ("uni-act", "uni-campus", "uni-schools", "uni-intl")]
    t.say("Here's what I can confirm from the university's official site: " + " ".join(x["information"] for x in facts))
    if re.search(r"naac|ugc|aicte|accredit|recogni|ranking|nirf|valid", t.a["_norm"]):
        t.say("On approvals: it's a state private university under the Adamas University Act 2014, and the official site references AICTE and NIRF reports. "
              "Third-party sites quote a NAAC grade but disagree with each other, so I won't state one — please check the official IQAC/NAAC page.")
    t.ask("Is there a particular programme or concern you'd like me to look at?")


@once
def h_discovery(t: Turn) -> None:
    """Trees A, B, P: qualification -> background -> interest -> recommend 3-4."""
    s, p = t.s, t.s.profile
    explicit = {"course_recommendation", "student_confusion"} & set(t.a["intents"])
    if not explicit and (("h_eligibility" in t.executed and current_course(s, t.a)) or {"h_uni_compare", "h_lateral", "h_migration", "h_exception", "h_complaint"} & t.executed):
        return
    t.trees.append("A_course_discovery" if "course_discovery" in t.a["intents"] else "B_course_recommendation")
    if "student_confusion" in t.a["intents"]:
        t.trees.append("P_confusion")
        t.say("That's completely normal — most students aren't sure at this stage, and we can narrow it down together without any pressure.")
    if p.qualification is None:
        t.ask(ask_qualification(s))
        return
    if p.qualification == "class12" and not (p.stream or p.subjects):
        t.ask(f"Which stream or subjects did {subject(s)} take in Class 12 — science (PCM/PCB), commerce, or arts/humanities?")
        return
    if not p.interests and not p.course_interest:
        if re.search(r"don'?t know|no idea|not sure", t.a["_norm"]):
            t.ask("Let's try it another way: which subjects do you actually enjoy, and which ones do you dislike? Even hobbies help — coding, drawing, debating, biology, business, helping people…")
        else:
            t.ask(f"What kind of work interests {subject(s)} — for example technology/AI, business, law, healthcare, science, media/design, or teaching?")
        return
    res = T.run(s, "recommend_courses", {})
    recs = res.get("recommendations", [])
    if not recs and p.course_interest:
        recs = []
    if not recs:
        t.say("Based on what you've shared, I couldn't find a programme that both matches those interests and fits the published eligibility.")
        alt = T.run(s, "recommend_courses", {"interests": []})
        recs = alt.get("recommendations", [])[:3]
        if recs:
            t.say("Here are the closest options you are eligible to consider:")
    else:
        lead = f"Based on {subj_poss(s)} background" + (f" ({p.stream}" + (f", {p.marks_12:g}%" if p.marks_12 else "") + ")" if p.stream else "") + \
               (f" and interest in {', '.join(p.interests[:3])}" if p.interests else "") + ", these fit best:"
        t.say(lead)
    lines = []
    for i, r in enumerate(recs[:4], 1):
        fee = f"{inr(r['fee_total'])} total (2026)" if r["fee_total"] else "fee not published"
        lines.append(f"{i}. {r['name']} — {r['duration_years']:g} yrs, {fee}. Why: {r['why']}. Careers: {', '.join(r['career_paths'][:2])}.")
    if lines:
        t.say("\n".join(lines))
        if p.marks_12 is None and p.qualification == "class12":
            t.ask(f"What percentage did {subject(s)} get (or expect) in Class 12? Then I can confirm eligibility and scholarships precisely.")
        else:
            t.ask("Which of these sounds closest to what you're looking for? I can compare any two, or check fees and scholarships.")
    t.done.add("recommendation")


@once
def h_eligibility(t: Turn) -> None:
    s, p = t.s, t.s.profile
    if "h_lateral" in t.executed or "h_migration" in t.executed:
        return
    t.trees.append("C_eligibility")
    if "subject_combination" in t.a["intents"]:
        t.trees.append("D_subject_combination")
    cid = current_course(s, t.a)
    if cid is None:
        if p.qualification and (p.marks_12 or p.marks_ug):
            acknowledge(t)
            if p.interests and "eligibility" in t.a["intents"]:
                t.say("You didn't name a programme, so here are the options that fit your profile and interests.")
            h_discovery(t)
        else:
            t.ask("Which programme would you like me to check — and what are your Class 12 marks and subjects?")
        return
    res = T.run(s, "check_eligibility", {"course": cid if cid != "btech" else "btech"})
    results = res.get("results") or [res]
    for r in results:
        if not r.get("course_name"):
            continue
        out = [f"{r['course_name']}: {r['status_label']}."]
        if r.get("satisfied"):
            out.append("✓ " + "; ✓ ".join(r["satisfied"]) + ".")
        if r.get("missing"):
            out.append("✗ " + "; ✗ ".join(r["missing"]) + ".")
        if r.get("conditions"):
            out.append("Still needed: " + "; ".join(r["conditions"]) + ".")
        for n in r.get("notes", []):
            out.append(n)
        if r.get("official_text"):
            out.append(f"(Official rule: {r['official_text']}.)")
        t.say(" ".join(out))
        if r.get("needs"):
            t.ask(f"Could you tell me {r['needs'][0]}?")
        if r.get("alternatives"):
            t.say("Good news — you still have options. Programmes in a similar area you can consider: " +
                  "; ".join(f"{x['name']} ({STATUS_LABEL[x['status']].lower()})" for x in r["alternatives"]) + ".")
            t.ask("Would you like details on any of these?")
    if res.get("note"):
        t.say(res["note"])
    t.done.add("eligibility")


@once
def h_marks(t: Turn) -> None:
    s = t.s
    t.trees.append("E_marks")
    for m in t.a["_facts"]["marks"]:
        if "obtained" in m:
            r = T.run(s, "calculate_percentage", {"obtained": m["obtained"], "total": m["total"], "level": m["level"]})
            if r.get("ok"):
                t.say(f"{m['obtained']:g} out of {m['total']:g} is {r['percentage']:g}% ({r['working']}).")
    if current_course(s, t.a):
        h_eligibility(t)
    else:
        t.ask("Which programme should I compare that against?")


@once
def h_gap(t: Turn) -> None:
    s, p = t.s, t.s.profile
    t.trees.append("F_gap_year")
    g = p.gap_years or 1
    t.say(f"About the {g:g}-year gap: the official eligibility table doesn't list a study gap as a disqualifying criterion — eligibility depends on {subj_poss(s)} qualifying exam, subjects and marks. "
          "Universities commonly ask for a short gap affidavit explaining the gap, so keep one ready (please confirm the exact format with admissions).")
    if re.search(r"drop(ped)? ?out|didn'?t (complete|finish)|incomplete", t.a["_norm"]):
        t.say("One important point: the qualification itself must be completed. If Class 12 wasn't finished, the first step is to complete it (a board exam or NIOS — though note B.Pharm doesn't accept open schooling).")
    if current_course(s, t.a) and "eligibility" not in t.a["intents"]:
        h_eligibility(t)
    elif not current_course(s, t.a):
        t.ask("Which programme are you considering? I'll check the rest of the criteria for you.")


@once
def h_lateral(t: Turn) -> None:
    s = t.s
    t.trees.append("G_lateral_entry")
    r = T.run(s, "check_lateral_entry", {})
    t.say("Yes — Adamas has an official lateral-entry route into the 2nd year of B.Tech. The rules: " + " ".join(LATERAL_ENTRY["btech"][:4]))
    if r.get("status") == "more_information_required":
        t.ask("Could you tell me " + r["needs"][0] + (" and your branch?" if "branch" not in r["needs"][0] else "?"))
    else:
        t.say(f"Your route: {r.get('route')}. {r.get('detail', '')} Conditions: {', '.join(r.get('conditions', []))}.")
        t.ask("Which B.Tech branch matches your diploma? I can give you its fees and scholarship position.")


@once
def h_migration(t: Turn) -> None:
    s = t.s
    t.trees.append("G_transfer")
    issue = "migration_credit_decision"
    decision_q = re.search(r"\b(how many credits|which (year|semester)|will (my )?credits|will (you|they) accept|guarantee|confirm (my|the) (credits|transfer)|decide)\b", t.a["_norm"])
    if s.unresolved.get(issue, 0) >= 1 and decision_q:
        s.unresolved[issue] += 1
        t.escalate = {"issue": issue, "reason": "official_authority_required",
                      "summary": "Student needs an official decision on migration/credit equivalence from another university."}
        return
    s.unresolved[issue] = s.unresolved.get(issue, 0) + 1
    t.say("Transferring from another university is possible under the official migration regulation: " + " ".join(LATERAL_ENTRY["migration"]) +
          " So the general rule is clear, but exactly which semester you'd join and which credits carry over is decided case by case by that committee.")
    t.say("To prepare: keep your mark sheets for every semester, the syllabus of your current programme, and a migration certificate/NOC from your current university.")
    t.ask("Which programme and semester are you in now, and at which university? I'll check whether its entry eligibility matches the Adamas programme.")


@once
def h_fees(t: Turn) -> None:
    s, p = t.s, t.s.profile
    if {"h_complaint", "h_financial"} & t.executed:
        return
    t.trees.append("H_fees")
    cid = current_course(s, t.a) or (s.recommended_courses[0] if s.recommended_courses else None)
    if cid == "btech":
        cid = "btech-cse"
        t.say("B.Tech fees depend on the branch: core branches (Civil, Mechanical) are about Rs 4.69 lakh in total, Electrical Rs 5.48 lakh, ECE Rs 5.73 lakh, and CSE with all its specialisations Rs 8.92 lakh (2026 schedule). Here's CSE in detail:")
    if cid is None:
        t.say("Fees depend on the programme. On the official 2026 schedule, whole-programme totals range from about Rs 1.96 lakh (B.A Bengali) to Rs 9.76 lakh (BA/BBA LL.B); most 4-year B.Sc/B.A programmes are Rs 3–4.5 lakh, BBA Rs 7.07 lakh, B.Tech CSE Rs 8.92 lakh and MBA Rs 8.12 lakh.")
        t.ask("Which programme should I break down for you?")
        return
    f = T.run(s, "get_fee_details", {"course": cid})
    if not f.get("published"):
        t.say(f.get("message", "That fee isn't published."))
        return
    t.say(f"{f['course']}: 1st semester {f['display']['first_semester']}, whole programme {f['display']['total']} — about {f['display']['average_per_year']} a year on average ({f['working']}).")
    if (p.marks_12 or p.marks_ug or p.entrance) and "scholarships" not in t.a["intents"]:
        sch = T.run(s, "get_scholarship_information", {"course": cid})
        if sch.get("best"):
            b = sch["best"]
            t.say(f"With {subj_poss(s)} profile, the best scholarship I can see is the {b['name']}: {b['detail']}. Only one scholarship applies, and it's awarded by the university, not guaranteed by me.")
    t.say(f["caveat"])
    if re.search(r"hostel|stay|accommodation", t.a["_norm"]):
        h_hostel(t)
    t.done.add("fees")
    if not (p.marks_12 or p.marks_ug):
        t.ask(f"If you share {subj_poss(s)} marks, I'll check which scholarship could reduce this.")


@once
def h_financial(t: Turn) -> None:
    s, p = t.s, t.s.profile
    if "h_uni_compare" in t.executed or "h_complaint" in t.executed:
        return
    t.trees.append("I_financial_objection")
    if "financial" not in s.objections:
        s.objections.append("financial")
    und = t.a["underlying"]
    if "affordability" not in p.concerns and ("affordability" in und or re.search(r"afford|expensive|costly|high", t.a["_norm"])):
        p.concerns.append("affordability")
    if "return_on_investment" in und and "return_on_investment" not in p.concerns:
        p.concerns.append("return_on_investment")
    if "parental_approval" in und:
        t.say("It makes sense that your parents are weighing the cost carefully — it's a big decision for a family.")
    else:
        t.say("That's a completely fair concern, and it's worth getting the real numbers before deciding.")
    cid = current_course(s, t.a) or (s.recommended_courses[0] if s.recommended_courses else None)
    if cid == "btech":
        cid = "btech-cse"
    if "return_on_investment" in und and "affordability" not in und:
        t.say("Whether it's 'worth it' really comes down to three things: the total cost after any scholarship, the realistic career outcomes for that programme, and whether it fits what you want to do. "
              "I'll be honest: I don't have verified official placement figures to quote, so I'd rather help you judge it on cost and career fit than give you marketing numbers.")
    if cid:
        f = T.run(s, "get_fee_details", {"course": cid})
        if f.get("published"):
            t.say(f"For {f['course']} the official 2026 figures are {f['display']['first_semester']} for the 1st semester and {f['display']['total']} in total.")
            sch = T.run(s, "get_scholarship_information", {"course": cid})
            if sch.get("best"):
                t.say(f"You appear to qualify for: {sch['best']['name']} — {sch['best']['detail']}.")
            alts = f.get("cheaper_related_options") or []
            if alts:
                t.say("Related programmes that cost less: " + "; ".join(a["display"] for a in alts[:2]) + ".")
    t.say("Other verified routes: the West Bengal Student Credit Card Scheme (state education loan for eligible WB students), "
          "the Merit-cum-Means free/half-free studentship (60%+ marks and a family-income limit), bank education loans, and AUAT/JEE/WBJEE rank scholarships.")
    if cid is None:
        t.ask("Which programme are you weighing up? I'll show you its exact cost, the scholarship you'd likely get, and a lower-cost alternative if there is one.")
    elif not und or und == ["parental_approval"]:
        t.ask("So I can help properly — is the main worry the total cost, the first payment, hostel costs, or whether the course will pay off?")
    elif not (p.marks_12 or p.marks_ug):
        t.ask(f"What are {subj_poss(s)} marks? That decides the merit scholarship band.")
    else:
        t.ask("Would you like me to work out the net cost after scholarship, or compare it with a lower-fee option?")


@once
def h_scholarship(t: Turn) -> None:
    s, p = t.s, t.s.profile
    t.trees.append("J_scholarships")
    cid = current_course(s, t.a) or (s.recommended_courses[0] if s.recommended_courses else None)
    if cid == "btech":
        cid = "btech-cse"
    r = T.run(s, "get_scholarship_information", {"course": cid} if cid else {})
    if r.get("message"):
        t.say(r["message"])
        return
    if r.get("options"):
        t.say(f"Under the official Scholarship Policy 2026-27" + (f" for {r['course']}" if r.get("course") else "") + ", " + subject(s) + " appear to qualify for:")
        t.say("\n".join(f"• {o['name']}: {o['detail']}" for o in r["options"]))
        if len(r["options"]) > 1 and r.get("best"):
            t.say(f"Only one scholarship can be held, so the highest — {r['best']['name']} — would apply.")
    else:
        t.say("Here's how the 2026-27 merit scholarship works: for UG, 95%+ gets 50% of the 1st-semester fee, 90–94.99% gets 25%, 85–89.99% gets 20%, 70–84.99% gets 10%. "
              "For PG, 80%+ gets 50% and 70–79.99% gets 25%. There are also AUAT (80%+ → 15%, 85%+ → 25%), JEE Main and WBJEE rank, CAT, CLAT, sibling, alumni, defence and sports scholarships, plus Merit-cum-Means.")
    t.say(r["guarantee"] + " " + r["applies_to"])
    if r.get("needs"):
        t.ask(f"Could you share {r['needs'][0]}" + ("" if cid else " and the programme you're interested in") + "?")
    elif not cid:
        t.ask("Which programme are you considering? I'll calculate the amount against its fee.")


@once
def h_placement(t: Turn) -> None:
    s = t.s
    t.trees.append("K_placement")
    cid = current_course(s, t.a)
    t.say("I want to be straight with you: no university can guarantee a job or a salary, and I don't have verified official placement figures in my knowledge base, so I won't quote a percentage or package. "
          "The university publishes 'Placement Statistics & Top Recruiters' and 'Student Placement Records' pages under its Career Development Centre — ask admissions for the latest official report for your specific programme, including median (not just highest) salary.")
    t.say("Third-party portals do publish numbers, but they vary a lot between sites, so treat them with caution.")
    if cid and cid in COURSE_BY_ID:
        c = COURSE_BY_ID[cid]
        t.say(f"What I can tell you is where {c['name']} typically leads: {', '.join(c['career_paths'])}. Outcomes depend heavily on internships, projects and skills built during the degree.")
        t.ask("What kind of role would you ideally like after graduating? I can tell you which skills to build alongside the degree.")
    else:
        t.ask("Which programme are you asking about? I'll walk you through the career paths it realistically opens up.")


@once
def h_career(t: Turn) -> None:
    s, p = t.s, t.s.profile
    t.trees.append("L_career")
    cid = current_course(s, t.a)
    if cid == "btech":
        cid = "btech-cse"
    if cid and cid in COURSE_BY_ID:
        r = T.run(s, "get_career_information", {"course": cid})
        t.say(f"After {r['course']}, common paths are: {', '.join(r['career_paths'])}. {r['skills_tip']} (These are typical roles, not a guarantee.)")
        if p.career_goal:
            t.say(f"For your goal of becoming a {p.career_goal}, focus on relevant internships and a portfolio of projects from the second year onwards.")
        t.ask("Does that match the direction you have in mind, or should we look at an alternative programme?")
    else:
        h_discovery(t)


@once
def h_compare(t: Turn) -> None:
    s = t.s
    t.trees.append("M_course_comparison")
    ids = [c for c in t.a["_facts"]["courses"] if c in COURSE_BY_ID][:3]
    if len(ids) < 2:
        ids = list(dict.fromkeys(ids + s.recommended_courses))[:2]
    if len(ids) < 2:
        t.ask("Which two programmes would you like me to compare?")
        return
    r = T.run(s, "compare_courses", {"courses": ids})
    for row in r.get("courses", []):
        fee = f"{inr(row['fee_total'])} total (~{inr(row['fee_per_year_avg'])}/yr)" if row["fee_total"] else "fee not published"
        ent = f"; entrance: {'/'.join(row['entrance'])}" if row["entrance"] else ""
        t.say(f"• {row['name']}: {row['duration_years']:g} years, {fee}; eligibility: {row['eligibility']}{ent}; your status: {row['your_status']}; focus: {row['focus']}; leads to {', '.join(row['career_paths'][:3])}.")
    t.say(r.get("note", ""))
    t.ask("What matters most to you — career direction, total cost, or how technical/creative the work is? Tell me and I'll say which fits you better.")


@once
def h_uni_compare(t: Turn) -> None:
    s = t.s
    t.trees.append("N_university_comparison")
    t.say("I'll keep this fair: I only have verified information about Adamas, not about other universities, so I won't make claims about them.")
    t.say("What I can confirm about Adamas: a 120-acre campus with ten schools; fees published per programme on the official 2026 schedule; a written scholarship policy (merit, AUAT, JEE/WBJEE rank, CAT, CLAT, sibling, sports, merit-cum-means); "
          "separate boys' and girls' hostels with wardens and Wi-Fi; a 24x7 women's helpline and anti-ragging committee; and collaborations with 85+ universities in 41 countries.")
    t.say("A good way to compare: (1) total cost after scholarship for the same programme, (2) each university's official placement report with median salary, (3) approvals/accreditation, (4) eligibility and entrance requirements, (5) hostel, commute and campus life.")
    if "cheaper" in t.a["_norm"] or "financial_concern" in t.a["intents"]:
        t.say("If the other offer is cheaper, the fair comparison is net cost after scholarships — tell me your marks and the programme and I'll work out the Adamas figure precisely.")
    t.ask("Which programme are you comparing, and what matters most to you in the decision?")


@once
def h_parent(t: Turn) -> None:
    s = t.s
    t.trees.append("O_parent")
    n = t.a["_norm"]
    if re.search(r"safe|security|ragging|daughter|girl", n):
        h_safety(t)
    if not t.parts:
        t.say("Thank you for reaching out — I'm happy to help you think this through for your child.")
    if s.profile.qualification is None:
        t.ask("To guide you well: is your child in Class 12 now, and which subjects and course are they considering?")


@once
def h_safety(t: Turn) -> None:
    t.trees.append("safety")
    t.say("On safety, here's what's verified on the official site: separate hostels for boys and girls, each with a warden and support team; a 24x7 Women Helpline (8479918015); "
          "an anti-ragging policy and committee; an Anti-Discrimination Cell; a student counselling centre and health facilities on campus.")


@once
def h_not_interested(t: Turn) -> None:
    s = t.s
    t.trees.append("Q_not_interested")
    t.say("Thank you for being honest about that — it matters. There's no point choosing a course you don't want, and I'm not here to push you into one.")
    if re.search(r"parent|forcing|force", t.a["_norm"]):
        t.say("When parents and students see things differently, it often helps to find a programme that connects what you actually enjoy with a path your parents can see a future in.")
    t.ask("Can I ask what's behind it — is it the subjects, a particular course, pressure, cost, or just not knowing what you'd enjoy?")


@once
def h_process(t: Turn) -> None:
    s = t.s
    t.trees.append("R_admission_process")
    r = T.run(s, "get_admission_process", {"course": current_course(s, t.a) or ""})
    t.say(("Here's the admission process" + (f" for {r['course']}" if r.get("course") else "") + ":\n") + "\n".join(f"{i}. {x}" for i, x in enumerate(r["steps"], 1)))
    t.say(r["deadline"])
    if re.search(r"auat|entrance|exam", t.a["_norm"]):
        t.say("AUAT is Adamas's own admission test; it's required for routes like MBA/law/LL.M/M.Tech (alongside CAT/CLAT/GATE) and a high AUAT score (80%+) earns a scholarship. Official AUAT dates for the next intake aren't published on the pages I checked — the helpdesk (9073905727) can confirm.")
    if not current_course(s, t.a):
        t.ask("Which programme are you applying for? I'll tell you if it needs an entrance test.")


@once
def h_urgency(t: Turn) -> None:
    t.trees.append("admission_urgency")
    t.say("The portal currently shows 'Admissions Open' but no closing date is published on the pages I checked, so I can't give you a deadline. "
          "Practical advice: apply early, because AUAT and early-payment scholarships depend on paying by the fee deadline. Call 1800 419 7423 to confirm dates for your programme.")


@once
def h_app_status(t: Turn) -> None:
    t.trees.append("S_application_status")
    if t.s.profile.admission_stage != "applied":
        t.s.profile.admission_stage = "applied"
    t.say("I'm not connected to the university's application system, so I can't see your application status — and I won't guess. "
          "The quickest way to get it is the AU Helpdesk (9073905727, also on WhatsApp at 7890236904) or the toll-free line 1800 419 7423; keep your application number and registered phone/email ready.")
    t.say("Meanwhile I can help with what usually comes next: document verification, fee payment and scholarship claims.")
    t.ask("Which programme did you apply for, and is there a step you're unsure about?")


@once
def h_documents(t: Turn) -> None:
    t.trees.append("T_documents")
    item = next(x for x in KNOWLEDGE if x["id"] == "adm-documents")
    t.say("Typical documents (general guidance — the official list for your programme should be confirmed with admissions): " + item["information"].split(": ", 1)[1])
    n = t.a["_norm"]
    if re.search(r"lost|don'?t have|missing|not received|haven'?t got", n):
        t.say("If a document is missing: for a lost mark sheet or certificate, your board/university issues duplicates; if results are fresh, a provisional certificate or the online mark sheet is commonly used until the original arrives. "
              "Whether Adamas accepts a substitute for your case is the admissions office's call — I won't promise an exception.")
        t.ask("Which document is missing, and why? I'll tell you the usual way to get it.")


@once
def h_hostel(t: Turn) -> None:
    t.trees.append("U_hostel")
    if any("Hostel rooms are AC" in x for x in t.parts):
        return
    t.say("Hostel (official): AC or non-AC rooms in single, double or triple occupancy; separate hostels for boys and girls, each with a warden; all hostels Wi-Fi enabled; meals — breakfast, lunch, high tea and supper — with a weekly menu set by the Executive Chef.")
    t.say("Official hostel fees aren't published. Third-party sites report roughly Rs 10,500–13,500 a month including food depending on room type — unverified, so please confirm with the helpdesk (9073905727).")


@once
def h_campus(t: Turn) -> None:
    t.trees.append("V_campus")
    t.say("Campus: Adamas Knowledge City, a 120-acre green campus on Barasat-Barrackpore Road, Barbaria, Jagannathpur, North 24 Parganas, Kolkata-700126. It has central and departmental libraries, labs, sports and fitness facilities, clubs, NSS, a health facility, a student counselling centre and a CCD café.")
    if re.search(r"visit|tour|come and see", t.a["_norm"]):
        t.say("You're welcome to visit — the website offers 'Visit Campus' and a virtual tour. To arrange a visit, call 1800 419 7423 or the helpdesk 9073905727.")


@once
def h_transport(t: Turn) -> None:
    s = t.s
    t.trees.append("W_transport")
    T.run(s, "get_transport_information", {"location": s.profile.location or ""})
    t.say("I don't have verified bus routes or transport fees — they aren't published on the official pages I checked, and I don't want to invent a route. The campus is on Barasat-Barrackpore Road (North 24 Parganas).")
    if s.profile.location:
        t.say(f"For pick-up availability from {s.profile.location}, the helpdesk (9073905727) can confirm current routes.")
    else:
        t.ask("Where would you be commuting from? I'll note it so the helpdesk can confirm the route.")


@once
def h_facilities(t: Turn) -> None:
    t.trees.append("V_campus")
    t.say("Student life and facilities on the official site: clubs, sports and fitness, art and culture, NSS, AU Times magazine, a student counselling centre, health facilities, facilities for differently-abled students, libraries and labs, and Wi-Fi in hostels.")


@once
def h_contact(t: Turn) -> None:
    t.say("Contacts (official): toll-free 1800 419 7423; AU Helpdesk 9073905727; WhatsApp 7890236904; 24x7 Women Helpline 8479918015; apply online at admissions.adamasuniversity.ac.in.")


@once
def h_follow_up(t: Turn) -> None:
    s = t.s
    T.run(s, "save_conversation", {})
    t.say("I can't send messages or emails myself in this demo, but I've saved your details and what we discussed. For a call back, use 'Request Call Back' on admissions.adamasuniversity.ac.in, or call 1800 419 7423 / WhatsApp 7890236904.")


@once
def h_complaint(t: Turn) -> None:
    s, n = t.s, t.a["_norm"]
    t.trees.append("X_complaint")
    if re.search(r"ragging|harass|abuse|threat|unsafe|assault", n):
        t.escalate = {"issue": "harassment" if "harass" in n else "ragging", "reason": "high_risk", "summary": "Safety/welfare report"}
        t.say("I'm really sorry this is happening. Your safety comes first: if you're in immediate danger, call 112. The 24x7 Women Helpline is 8479918015, and the university has an anti-ragging committee.")
        return
    if "complaint" not in s.profile.concerns:
        s.profile.concerns.append("complaint")
    issue = None
    if re.search(r"refund", n):
        issue = "refund_dispute"
    elif re.search(r"fee (dispute|charged|overcharged)|charged (me )?(extra|wrong|twice)", n):
        issue = "fee_dispute"
    elif re.search(r"formal (complaint|grievance)|grievance|take action|escalate (this|my complaint)", n):
        issue = "formal_grievance"
    if issue:
        if s.unresolved.get(issue, 0) >= 1:
            s.unresolved[issue] += 1
            t.escalate = {"issue": issue, "reason": "official_authority_required", "summary": f"Student needs official action on: {issue.replace('_', ' ')}"}
            return
        s.unresolved[issue] = 1
        t.say("I'm sorry you're dealing with this — thank you for telling me.")
        t.say("A refund, fee dispute or formal grievance needs an official decision, which I can't make. The right route is a written request to the admissions/accounts office (helpdesk 9073905727 or 1800 419 7423) with your application number, payment receipts and dates.")
        t.ask("Could you tell me what was paid, when, and what you were told? If you'd like, I can then hand this to our specialist admissions AI to record it formally.")
        return
    t.say("I'm sorry about that — thank you for telling me. I'd like to understand exactly what happened so I can actually help.")
    if re.search(r"wrong|incorrect|misled|told me", n):
        t.say("If you were given information that doesn't match, tell me what you were told and I'll check it against the official sources right now.")
        t.ask("What were you told, and about which programme?")
        return
    t.ask("What happened, and when? Once I understand it, I'll tell you what I can resolve here and the right official channel for anything I can't.")


@once
def h_specialist_request(t: Turn) -> None:
    s = t.s
    s.specialist_requests += 1
    t.trees.append("request_specialist")
    if s.specialist_requests >= 2:
        t.escalate = {"issue": "explicit_request", "reason": "explicit_request", "summary": s.profile.concerns[-1] if s.profile.concerns else "Student asked for the specialist twice."}
        return
    t.say("Of course. Just so you know, I can handle most things right here — eligibility, fees, scholarships, course choice, the admission process and more — and our specialist is also an AI (for a person, the admissions line is 1800 419 7423).")
    t.ask("What's the issue you'd like help with? If an official decision is required, I'll record an admissions-office follow-up case.")


@once
def h_exception(t: Turn) -> None:
    s, p = t.s, t.s.profile
    s.exception_requests += 1
    t.trees.append("special_admission_situation")
    if s.exception_requests >= 2:
        t.escalate = {"issue": "exception_request", "reason": "exceptional_admission_decision",
                      "summary": f"Student requests an exception to published criteria for {course_name(current_course(s, t.a))}."}
        return
    cid = current_course(s, t.a)
    if cid and cid in COURSE_BY_ID:
        r = T.run(s, "check_eligibility", {"course": cid})
        t.say(f"I understand — being close to the line is frustrating. For {r['course_name']} the published rule is: {r['official_text']}. "
              + (("Where you stand: " + "; ".join(r["missing"]) + ". ") if r.get("missing") else ""))
    t.say("I'm not able to grant exceptions to the published criteria, and I'd rather be honest than give you false hope. But you do have real options:")
    opts = []
    if cid and cid in COURSE_BY_ID:
        alts = T.run(s, "recommend_courses", {"interests": COURSE_BY_ID[cid]["interest_tags"], "published_only": True, "similar_to": cid}).get("recommendations", [])
        alts = [a for a in alts if a["course_id"] != cid][:3]
        if alts:
            opts.append("programmes in the same area you're eligible for: " + ", ".join(a["name"] for a in alts))
        if COURSE_BY_ID[cid]["lateral_entry"]:
            opts.append("a diploma now and lateral entry into 2nd-year B.Tech later (50% in the diploma)")
    opts.append("an improvement/supplementary exam through your board to raise your aggregate")
    t.say("\n".join(f"• {o}" for o in opts))
    t.ask("Would you like me to go through any of these with you?")


@once
def h_unknown(t: Turn) -> None:
    s, n = t.s, t.a["_norm"]
    t.trees.append("Z_unknown")
    items = [x for x in search_kb(None, n, min_share=0.5) if x["verification_status"] != "unknown"][:2]
    if items and len(n.split()) > 2:
        for x in items:
            label = {"verified": "", "official_no_detail": " (the official site mentions this without details)",
                     "secondary": " (third-party, unverified)", "general_guidance": " (general guidance)"}[x["verification_status"]]
            t.say(x["information"] + label)
        t.ask("Did that answer it, or shall I look at it from a different angle?")
        return
    key = "unknown:" + " ".join(n.split()[:4])
    s.unresolved[key] = s.unresolved.get(key, 0) + 1
    if len(n.split()) <= 2 and s.last_question:
        t.say("Sorry, I didn't quite catch that.")
        t.ask(s.last_question)
        return
    t.say("I don't have verified information on that specific point, and I'd rather not guess.")
    t.ask("Could you tell me a bit more about what you need — is it about a programme, eligibility, fees, campus life, or something else? The helpdesk (9073905727) can also confirm anything outside what I hold.")


# ------------------------------------------------------------------------------ dispatch
DISPATCH: list[tuple[str, Callable[[Turn], None]]] = [
    ("request_specialist", h_specialist_request),
    ("exception_request", h_exception),
    ("complaint", h_complaint),
    ("closing", h_closing),
    ("greeting", h_greeting),
    ("not_interested", h_not_interested),
    ("existing_application", h_app_status),
    ("admission_status", h_app_status),
    ("migration", h_migration),
    ("lateral_entry", h_lateral),
    ("marks_calculation", h_marks),
    ("gap_year", h_gap),
    ("course_comparison", h_compare),
    ("eligibility", h_eligibility),
    ("subject_combination", h_eligibility),
    ("university_comparison", h_uni_compare),
    ("financial_concern", h_financial),
    ("fees", h_fees),
    ("scholarships", h_scholarship),
    ("placement", h_placement),
    ("career", h_career),
    ("student_confusion", h_discovery),
    ("course_recommendation", h_discovery),
    ("course_discovery", h_discovery),
    ("decision_assistance", h_discovery),
    ("admission_process", h_process),
    ("application_process", h_process),
    ("entrance_examination", h_process),
    ("admission_urgency", h_urgency),
    ("documentation", h_documents),
    ("safety", h_safety),
    ("hostel", h_hostel),
    ("campus", h_campus),
    ("transportation", h_transport),
    ("facilities", h_facilities),
    ("student_life", h_facilities),
    ("university_information", h_university_info),
    ("contact", h_contact),
    ("parent_concern", h_parent),
    ("follow_up", h_follow_up),
]

CONTINUE_TREES = {
    "A_course_discovery": h_discovery, "B_course_recommendation": h_discovery, "P_confusion": h_discovery, "C_eligibility": h_eligibility,
    "D_subject_combination": h_eligibility, "E_marks": h_eligibility, "F_gap_year": h_eligibility, "H_fees": h_fees,
    "I_financial_objection": h_financial, "J_scholarships": h_scholarship, "G_lateral_entry": h_lateral, "G_transfer": h_migration,
    "L_career": h_career, "M_course_comparison": h_compare, "W_transport": h_transport, "Q_not_interested": h_discovery,
}
FACT_ONLY = {"other", "academic_qualification", "uncertainty", "subject_combination", "marks_calculation", "parent_concern"}


def compose(s: Session, a: dict[str, Any], agent: str = "primary") -> Turn:
    t = Turn(s, a, agent)
    intents = a["intents"]
    if a["repeated"]:
        t.trees.append("Y_repeated")
        t.say("Let me put that more simply.")
    ran: list[Callable[[Turn], None]] = []
    # continue the previous tree when the student is just answering our question with facts
    facts = a["_facts"]
    gave_facts = any(facts.get(k) for k in ("marks", "subjects", "stream", "qualification", "courses", "gap_years", "location")) or extract_interests(a["_norm"])
    if set(intents) <= FACT_ONLY and s.last_tree in CONTINUE_TREES and (gave_facts or "other" in intents):
        if not ("marks_calculation" in intents and any("obtained" in m for m in facts["marks"])):
            CONTINUE_TREES[s.last_tree](t)
            ran.append(CONTINUE_TREES[s.last_tree])
    for intent, fn in DISPATCH:
        if len(ran) >= 3 or t.escalate:
            break
        if intent in intents and fn.__name__ not in t.executed:
            fn(t)
            ran.append(fn)
    is_question = "?" in a["_norm"] or re.match(r"^(what|how|is|are|do|does|can|which|when|where|who|why)\b", a["_norm"].strip())
    if not ran:
        if gave_facts and (facts.get("courses") or (s.profile.interests and not is_question)):
            (h_eligibility if (facts.get("courses") and (s.profile.marks_12 or s.profile.marks_ug)) else h_discovery)(t)
        else:
            h_unknown(t)
    if a["repeated"] and len(t.parts) > 2:
        t.parts = t.parts[:1] + [p.split(". ")[0].rstrip(".") + "." for p in t.parts[1:3]]
    return t


def _decision_path(a: dict[str, Any], t: Turn, tools_used: list[str], ev: dict[str, Any] | None) -> list[str]:
    path = [f"understand: intents={a['intents']}", f"underlying={a['underlying'] or ['none']}", f"user_type={a['user_type']}, emotion={a['emotion']}"]
    path.append(f"context: missing={a['missing_information'] or ['none']}")
    path.append(f"trees: {t.trees or ['none']}")
    path.append(f"tools: {tools_used or ['none']}")
    if ev:
        path.append(f"escalation: {'APPROVED ' + str(ev['reason_code']) if ev['should_escalate'] else 'declined (' + '; '.join(ev['blocked_by']) + ')'}")
    return path


def handle_message(s: Session, text: str) -> dict[str, Any]:
    """Handle every typed turn with Tara; escalation creates an office case, never an AI handoff."""
    s.add("user", text)
    before = len(s.tool_calls)
    a = analyse(s, text)
    t = compose(s, a)
    ev = None
    replies: list[dict[str, str]] = []
    if t.escalate:
        ev = T.run(s, "evaluate_escalation", {"issue": t.escalate["issue"], "reason": t.escalate["reason"]})
        if ev.get("should_escalate"):
            case = T.run(s, "create_specialist_case", {
                "case_type": ev.get("reason_code") or t.escalate["issue"],
                "details": t.escalate.get("summary") or t.escalate["issue"],
            })
            prefix = " ".join(t.parts).strip()
            if case.get("ok"):
                msg = (prefix + "\\n\\n" if prefix else "") + (
                    f"I've recorded this for admissions-office review. Your reference is {case['case_id']}. "
                    "This is a request record only; it does not mean staff have been contacted or a decision has been made."
                )
                s.outcome = "admissions_office_case_created"
            else:
                msg = (prefix + "\\n\\n" if prefix else "") + (
                    "This needs an official admissions-office decision. Please contact 1800 419 7423 "
                    "or AU Helpdesk 9073905727."
                )
                s.outcome = "needs_admissions_office"
            s.add("assistant", msg, intents=a["intents"], trees=t.trees)
            replies.append({"agent": "primary", "text": msg})
        else:
            t.say("I'll keep helping you with this myself.")
    if not replies:
        q = t.questions[0] if t.questions else None
        body = "\\n\\n".join(t.parts)
        msg = (body + ("\\n\\n" + q if q else "")).strip()
        s.last_question = q or s.last_question
        s.add("assistant", msg, intents=a["intents"], trees=t.trees)
        replies.append({"agent": "primary", "text": msg})
    if t.trees:
        s.last_tree = next((x for x in reversed(t.trees) if x in CONTINUE_TREES), s.last_tree)
    for topic in t.done:
        if topic not in s.answered_topics:
            s.answered_topics.append(topic)
    tools_used = [c["tool"] for c in s.tool_calls[before:]]
    T.run(s, "save_conversation", {})
    return {"session_id": s.id, "replies": replies, "current_agent": "primary", "intents": a["intents"],
            "underlying": a["underlying"], "trees": t.trees, "tools_used": tools_used, "escalation": ev,
            "decision_path": _decision_path(a, t, tools_used, ev), "profile": s.profile.known(), "transfer": None,
            "specialist_case": s.specialist_case}
