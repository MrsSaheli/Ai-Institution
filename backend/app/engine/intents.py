"""Multi-label intent recognition + underlying-concern detection (Part 5, steps 1-3)."""

from __future__ import annotations

import re
from typing import Any

INTENTS = [
    "university_information", "course_discovery", "course_recommendation", "eligibility", "academic_qualification",
    "subject_combination", "marks_calculation", "admission_process", "application_process", "entrance_examination",
    "fees", "scholarships", "financial_concern", "placement", "career", "university_comparison", "course_comparison",
    "parent_concern", "student_confusion", "decision_assistance", "admission_urgency", "campus", "hostel", "transportation",
    "facilities", "student_life", "existing_application", "admission_status", "documentation", "complaint", "uncertainty",
    "unusual_circumstances", "special_admission_situation", "request_specialist", "follow_up", "closing", "other",
    # sub-intents used for routing (map onto the 37 above in reports)
    "greeting", "gap_year", "lateral_entry", "migration", "not_interested", "safety", "contact", "exception_request",
]

RULES: list[tuple[str, str]] = [
    ("greeting", r"^\s*(hi|hello|hey|namaste|good (morning|afternoon|evening)|hii+)\b[\s!.,]*$"),
    ("greeting", r"^\s*(hi|hello|hey|namaste)\b"),
    ("closing", r"\b(bye|goodbye|that'?s all|nothing else|thank you,? that'?s it|end the (call|chat)|i'?m done|no more questions)\b"),
    ("university_information", r"\b(about (adamas|the university)|tell me about adamas|is adamas (good|recognised|recognized|approved|private|ugc)|naac|ugc|aicte|ranking|nirf|accredit|established|chancellor|how old is)\b"),
    ("course_discovery", r"\b(what courses|which courses|courses (do you|are) (offer|available)|programs? (offered|available)|what can i study|want to study|options after|after class 12|after graduation|list of courses|interested in|i like|i love|passion|want a career in|career in)\b"),
    ("course_recommendation", r"\b(which course|best course|suggest|recommend|what should i (take|choose|study|do)|right course|suits? me|good for me|course for me)\b"),
    ("eligibility", r"\b(eligib|qualify|can i (get into|take|apply for|join|do|study|pursue|enrol+|get admission)|am i (able|allowed)|cut ?off|minimum (marks|percentage)|required (marks|percentage)|enough (marks|for)|will i get admission|get admission)\w*"),
    ("academic_qualification", r"\b(class 12|board|cbse|icse|isc|wbchse|diploma|graduat|degree|passed|nios|open school|state board|igcse|ib board|a levels?)\b"),
    ("subject_combination", r"\b(pcm|pcb|pcmb|without (maths|mathematics|biology|physics|chemistry)|(didn'?t|did not|no|never) (study|take|have) (maths|mathematics|biology|physics|chemistry)|subject combination|which subjects|commerce student|arts student|from commerce|from arts|humanities)\b"),
    ("marks_calculation", r"\b(\d{2,4}\s*(/|out of)\s*\d{2,4}|what'?s my percentage|calculate|convert (cgpa|sgpa)|aggregate)\b"),
    ("admission_process", r"\b(how (do|can) i (apply|get admission|take admission)|admission process|admission procedure|steps to (apply|join)|how to apply|what happens after|selection process|merit list|counsell?ing)\b"),
    ("application_process", r"\b(application form|apply online|application fee|fill the form|registration|portal|book (a|my) seat)\b"),
    ("entrance_examination", r"\b(auat|entrance|cat\b|mat\b|xat|clat|gate\b|jee|wbjee|cuet|exam date|admission test)\b"),
    ("fees", r"\b(fee|fees|cost|price|how much|tuition|semester fee|total (cost|amount)|charges|payment|installment|instalment|emi)\b"),
    ("scholarships", r"\b(scholarship|discount|waiver|concession|merit award|free ?ship|studentship)\w*"),
    ("financial_concern", r"\b(too expensive|expensive|can'?t afford|cannot afford|unable to (pay|afford)|costly|high fees?|fees are (high|too)|not worth|worth the money|worth it|poor family|financial(ly)? (problem|issue|difficult|weak)|can'?t pay|cannot pay|unable to pay|can'?t manage|cannot manage|money (problem|issue)|loan|budget|afford|cheaper)\b"),
    ("placement", r"\b(placement|placed|package|salary|lpa|recruiter|companies (come|visit)|job guarantee|get a job|jobs? after|hiring|ctc)\b"),
    ("career", r"\b(career|future scope|scope (of|in|after)|what can i do after|job roles?|good for (the )?future|prospects|become a|work as|higher studies|after this course)\b"),
    ("university_comparison", r"\b(why (should i )?(choose|pick|join) adamas|compare adamas|adamas (vs|versus|or)|better than adamas|other universit(y|ies)|another universit|other college|another college|\bvs\b.*universit|jis|brainware|techno india|amity|lpu|manipal|sister nivedita|kiit|vit\b|srm|iem\b|heritage|nshm|presidency)\b"),
    ("course_comparison", r"\b(compare|comparison|difference between|vs\.?|versus|which is better|better option|or should i)\b"),
    ("parent_concern", r"\b(my (son|daughter|child|kid|ward)|as a parent|i am (a |the )?(parent|father|mother|guardian)|we as parents)\b"),
    ("student_confusion", r"\b(confused|don'?t know what (to do|course)|no idea (what|which)|can'?t decide|not sure what|lost|clueless|help me decide|what to choose)\b"),
    ("decision_assistance", r"\b(should i|help me (choose|decide|pick)|is it a good idea|worth (it|taking)|make (a|the) (decision|choice)|pros and cons)\b"),
    ("admission_urgency", r"\b(last date|deadline|closing|seats? (left|available|filling)|urgent|before (it|seats) (fill|close)|when does admission (close|end)|how much time)\b"),
    ("campus", r"\b(campus|location|where is (adamas|the university|it)|address|visit|tour|infrastructure|library|labs?\b|classroom)\b"),
    ("hostel", r"\b(hostel|accommodation|room|stay|mess|food|canteen|pg\b|paying guest|dorm)\b"),
    ("transportation", r"\b(bus|transport\w*|commute|travel (to|from)|how (do i|to) reach|shuttle|train|metro|pick ?up)\b"),
    ("facilities", r"\b(facilit|gym|sports|wifi|wi-fi|medical|health cent|library|lab)\w*"),
    ("student_life", r"\b(student life|clubs?|fest|events|culture|extracurricular|social life|activities|nss)\b"),
    ("existing_application", r"\b(already applied|i applied|my application|submitted (my )?(form|application|documents)|application (number|id))\b"),
    ("admission_status", r"\b(status of my|application status|admission status|did i get (in|selected|admission)|when will i (hear|know)|result of my application|offer letter)\b"),
    ("documentation", r"\b(documents?|certificate|marksheet|mark sheet|migration certificate|tc\b|transfer certificate|aadhaar|photo|affidavit|proof|lost my|don'?t have (my|the) )\w*"),
    ("complaint", r"\b(ragging me|ragged|being ragged|harass(ed|ing) me|bully(ing)? me|bullied|threaten(ed|ing) me|assault(ed)?|someone is (ragging|harassing|threatening))\b"),
    ("complaint", r"\b(complain|complaint|unhappy|not happy|wrong information|incorrect information|misled|misguided|cheated|bad experience|nobody (called|responded)|no response|rude|problem with (your|the) (staff|counsell?or)|refund)\w*"),
    ("uncertainty", r"\b(not sure|maybe|unsure|i don'?t know|might|thinking about|considering)\b"),
    ("gap_year", r"\b(gap|drop(ped)? (a |out|year)|took a break|year off|break in (my )?studies)\b"),
    ("lateral_entry", r"\b((enter|join|get into|admission (in|into|to))[\w\s.]{0,15}(2nd|second|3rd|third) year|lateral|direct(ly)? (in|into|to) (the )?(2nd|second) year|second year (admission|entry)|after (my )?diploma|polytechnic)\b"),
    ("migration", r"\b(transfer (from|to|my)|migrat|switch (from|universit)|change (my )?universit|move (from|to) (another|adamas)|credit transfer)\w*"),
    ("unusual_circumstances", r"\b(failed|backlog|compartment|supplementary|studied (abroad|outside india)|foreign (board|qualification)|igcse|a levels?|ib board|nios|open school|changed (my )?stream|different board|improvement exam|medical (issue|condition)|disability)\b"),
    ("special_admission_situation", r"\b(exception|special (case|consideration|permission)|relax(ation)?|lower the (cut ?off|requirement)|bend the rules?|management quota|donation|admit me anyway|just \d+% short|only \d+(\.\d+)? (marks|percent) (less|short))\b"),
    ("exception_request", r"\b(exception|special (consideration|permission|approval)|relax (the )?(rule|criteria|cut ?off|eligibility)|lower the (cut ?off|requirement)|bend the rules?|admit me anyway|make an exception|waive (the )?(eligibility|requirement|criteria))\b"),
    ("request_specialist", r"\b(speak|talk|connect|transfer)\w* (to|with) (a |an |the )?(human|person|someone|real|specialist|senior|counsell?or|officer|manager|admission (team|office|officer))|\b(human|real person|senior counsell?or|specialist|supervisor|manager)\b.*\b(please|now|want|need)\b|\bescalate\b"),
    ("follow_up", r"\b(call me back|callback|call back|follow up|email me|send me (details|info|brochure)|whatsapp me|remind me|contact me later)\b"),
    ("not_interested", r"\b(not interested|don'?t want to study|forcing me|parents are forcing|don'?t want to (go|join|do)|hate studying|no interest)\b"),
    ("safety", r"\b(safe(ty)?|security|ragging|harass\w*|girls? (safe|hostel)|women safety|cctv|bully\w*)\b"),
    ("contact", r"\b(phone number|contact (number|details)|email (id|address)|helpline|whatsapp number|how (do|can) i contact|toll ?free)\b"),
]

UNDERLYING: list[tuple[str, str]] = [
    ("affordability", r"\b(can'?t afford|cannot afford|unable to pay|cannot pay|can'?t pay|poor|financial(ly)? (weak|problem|difficult)|family can'?t|money (problem|issue)|loan)\b"),
    ("return_on_investment", r"\b(worth (the money|it)|not worth|roi|value for money|return on)\b"),
    ("placement_uncertainty", r"\b(will i get a job|job guarantee|placement (is|are) (bad|poor)|no jobs?|unemploy)\w*"),
    ("reputation", r"\b(reputation|good university|is adamas good|recogni[sz]ed|fake|valid degree|ranking)\b"),
    ("parental_approval", r"\b(my parents (think|say|want|don'?t)|parents are (against|forcing|worried)|family (doesn'?t|won'?t) (agree|allow))\b"),
    ("competitor_pull", r"\b(other (college|university)|another (college|university)|cheaper elsewhere|got admission (in|at) )\b"),
    ("academic_risk", r"\b(low marks|less marks|borderline|failed|backlog|not eligible|won'?t qualify|short by)\b"),
    ("safety", r"\b(safe(ty)?|ragging|harass|security)\b"),
    ("career_direction", r"\b(confused|which course|future|career|don'?t know what)\b"),
]


def classify(text_norm: str, facts: dict[str, Any] | None = None) -> dict[str, Any]:
    t = text_norm
    hits: dict[str, int] = {}
    for intent, pat in RULES:
        if re.search(pat, t):
            hits[intent] = hits.get(intent, 0) + 1
    facts = facts or {}
    if facts.get("marks") and "marks_calculation" not in hits and re.search(r"/|out of", t):
        hits["marks_calculation"] = 1
    if facts.get("courses") and ("eligibility" not in hits) and facts.get("marks"):
        hits["eligibility"] = hits.get("eligibility", 0) + 1
    if facts.get("gap_years"):
        hits["gap_year"] = 1
        hits.setdefault("unusual_circumstances", 1)
    # "is X better than Y" with two courses -> comparison
    if len(facts.get("courses", [])) >= 2 and re.search(r"better|compare|difference|\bor\b|vs", t):
        hits["course_comparison"] = 2
        hits.pop("university_comparison", None) if not re.search(r"universit|college|adamas (vs|or)", t) else None
    # greeting only if nothing else
    if "greeting" in hits and len(hits) > 1:
        hits.pop("greeting")
    if "exception_request" in hits:
        hits["special_admission_situation"] = 1
    if not hits:
        hits["other"] = 1
    underlying = [name for name, pat in UNDERLYING if re.search(pat, t)]
    order = sorted(hits, key=lambda k: (-hits[k], INTENTS.index(k) if k in INTENTS else 99))
    return {"intents": order, "underlying": underlying}
