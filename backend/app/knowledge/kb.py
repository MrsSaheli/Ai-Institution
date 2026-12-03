"""Knowledge base: university facts, scholarship policy, hostel, campus, placements, process.

verification_status values
  verified            - read on an official Adamas page / official PDF
  official_no_detail  - the official site mentions it but gives no detail
  secondary           - only third-party portals report it (never stated as fact)
  general_guidance    - common practice, clearly labelled as guidance
  unknown             - not found; the agent must say so
"""

from __future__ import annotations

from typing import Any

from app.knowledge.catalog import VERIFIED_ON

HOME = "https://adamasuniversity.ac.in/"
ADM = "https://admissions.adamasuniversity.ac.in/"
ADM26 = "https://www.adamasuniversity.ac.in/admissions-2026/"
HOSTEL = "https://adamasuniversity.ac.in/hostel-and-food/"
SCH_PDF = "https://s3-ap-south-1.amazonaws.com/ricedigitals3bucket/AUPortalContent/2026/05/05161032/AU-Scholarship-Policy-AY-2026-27.pdf"
LATERAL = "https://adamasuniversity.ac.in/lateral-entry-migration/"
FEES = "https://adamasuniversity.ac.in/national-fees/"

CONFIDENCE = {"verified": 0.95, "official_no_detail": 0.6, "secondary": 0.3, "general_guidance": 0.5, "unknown": 0.0}


def k(kid: str, category: str, info: str, status: str, url: str | None, source: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": kid,
        "category": category,
        "information": info,
        "verification_status": status,
        "source": source,
        "source_url": url,
        "last_verified": VERIFIED_ON,
        "confidence": CONFIDENCE[status],
        **extra,
    }


KNOWLEDGE: list[dict[str, Any]] = [
    # ---- University ----
    k("uni-address", "university", "Adamas University, Barasat-Barrackpore Road, Barbaria, P.O. Jagannathpur, District 24 Parganas (North), Kolkata-700 126, West Bengal, India.", "verified", HOME, "Official website footer"),
    k("uni-act", "university", "Adamas University is a private state university established under the Adamas University Act, 2014 (West Bengal).", "verified", HOME, "Official website (links the Adamas University Act 2014)"),
    k("uni-campus", "campus", "The university describes its campus as a 120-acre green campus (Adamas Knowledge City), built so students and faculty can live and learn on one campus.", "verified", HOME, "Official website / Hostel and Food page"),
    k("uni-schools", "university", "Ten schools: Engineering & Technology; Basic & Applied Sciences; Liberal Arts & Culture Studies; Law & Justice; Business; Life Science & Biotechnology; Health & Medical Sciences; Education; Smart Agriculture; Media & Communication — plus a Centre for Lifelong Learning.", "verified", HOME, "Official website"),
    k("uni-intl", "university", "The university states collaborations with more than 85 universities in 41 countries, and students and faculty from more than 25 countries.", "verified", HOME, "Official website"),
    k("uni-chancellor", "university", "Prof. (Dr.) Samit Ray is listed as Chancellor.", "verified", HOME, "Official website"),
    k("uni-approvals", "university", "The official site references NIRF reports, AICTE, IQAC and NAD. Third-party portals report a NAAC grade, but they disagree (A vs A+), so the grade must be checked on the official NAAC/IQAC page.", "official_no_detail", HOME, "Official website"),
    # ---- Contacts ----
    k("contact-phone", "contact", "Toll-free admissions line: 1800 419 7423.", "verified", HOME, "Official website / admissions portal"),
    k("contact-helpdesk", "contact", "AU Helpdesk: 9073905727. WhatsApp: 7890236904.", "verified", HOME, "Official website"),
    k("contact-women", "contact", "24x7 Women Helpline: 8479918015.", "verified", HOME, "Official website"),
    k("contact-email", "contact", "General enquiry email reported as contactus@adamasuniversity.ac.in (not shown on the pages checked).", "secondary", None, "Third-party portals"),
    k("contact-portal", "contact", "Online applications: admissions.adamasuniversity.ac.in ('Book Your Seat Today' and 'Request Call Back').", "verified", ADM, "Official admissions portal"),
    # ---- Admissions ----
    k("adm-open", "admission", "The admissions portal shows 'Admissions Open 2026' and invites applications online. No closing date is published on the portal pages checked.", "verified", ADM26, "Official admissions pages"),
    k("adm-routes", "admission", "Entrance requirements on the official eligibility table: MBA needs CAT/MAT/XAT/AUAT; BA LL.B and BBA LL.B need CLAT/AUAT; LL.M needs AUAT; M.Tech references GATE/AUAT. Other programmes list only qualifying-exam marks and subjects.", "verified", "https://adamasuniversity.ac.in/courses-and-eligibility/", "Official eligibility table"),
    k("adm-auat", "admission", "AUAT (Adamas University Admission Test) is the university's own test, used for admission routes and for AUAT-based scholarships. Official AUAT dates for the next intake are not published on the pages checked.", "official_no_detail", SCH_PDF, "Official scholarship policy and eligibility table"),
    k("adm-process", "admission", "Typical steps: (1) choose a programme and check eligibility; (2) apply online on the admissions portal; (3) take the required entrance test if the programme needs one (AUAT/CAT/CLAT/GATE etc.); (4) document verification; (5) pay the booking/admission fee to confirm the seat; (6) claim any scholarship you qualify for before the fee deadline.", "general_guidance", ADM, "Derived from official pages; step order is general guidance"),
    k("adm-payment-scheme-2026", "fees", "For the 2026 cycle (valid until 31 March 2026) the policy described an advance payment of Rs 60,000 (Rs 43,800 admission fee + Rs 18,000 part of 1st-semester fee), with the balance due within 30 days of booking. This window has passed; ask admissions for the current booking amount.", "verified", SCH_PDF, "Scholarship Policy 2026-27 PDF"),
    k("adm-wbjee", "admission", "B.Tech admissions are also commonly made through WBJEE counselling (West Bengal domicile) or JEE Main ranks; the scholarship policy has JEE-Main and WBJEE rank scholarships for B.Tech.", "verified", SCH_PDF, "Scholarship Policy 2026-27 PDF"),
    k("adm-documents", "documents", "Documents usually needed: Class 10 and 12 mark sheets and pass certificates; graduation mark sheets/degree (for PG); entrance scorecard (if applicable); photo ID (Aadhaar or similar); passport-size photographs; migration/transfer certificate from the previous board/university; category or domicile certificate if claiming a benefit; gap affidavit if there is a study gap. The official list for your programme must be confirmed with admissions.", "general_guidance", None, "General Indian admissions practice — not an official Adamas list"),
    k("adm-gap", "admission", "The official eligibility table does not list a study gap as a disqualifying criterion. Eligibility is judged on the qualifying exam, subjects and marks. Universities commonly ask for a gap affidavit/certificate explaining the gap.", "general_guidance", "https://adamasuniversity.ac.in/courses-and-eligibility/", "Official eligibility table (absence of a gap rule) + general practice"),
    k("adm-open-school", "admission", "For B.Pharm, open-schooling (e.g., NIOS) 10+2 holders are not eligible. No such exclusion is stated for other programmes.", "verified", "https://adamasuniversity.ac.in/courses-and-eligibility/", "Official eligibility table"),
    k("adm-lateral", "admission", "Lateral entry to 2nd-year B.Tech: Diploma in Engineering (relevant branch) with 50% aggregate or CGPA 5.0, or B.Sc with Mathematics with 50% or CGPA 5.0; merit-based; bridge courses may apply; capped at 10% of intake; never into 1st year or beyond 2nd year.", "verified", LATERAL, "Official lateral entry / migration regulation"),
    k("adm-migration", "admission", "Migration from another university: the student must be in a programme with the same entry eligibility; a university Equivalence Committee recommends each case (credit mapping is case by case).", "verified", LATERAL, "Official lateral entry / migration regulation"),
    k("adm-international", "admission", "For qualifications from outside India or uncommon boards, Indian universities usually require an equivalence certificate (e.g., from the Association of Indian Universities). Adamas states it has students from 25+ countries, but its international-admission procedure was not found on the pages checked.", "general_guidance", HOME, "Official website (international presence) + general practice"),
    # ---- Fees / finance ----
    k("fee-basis", "fees", "Fees quoted are the official '1st Sem Fees 2026' and 'Total Fees 2026' (whole programme) from the national fee page. The page does not say whether the total includes admission, exam or other one-time charges, and hostel is separate. Fees for the 2027 intake may differ.", "verified", FEES, "Official national fee page"),
    k("fee-credit-card", "fees", "The West Bengal Student Credit Card Scheme is listed as available (state-government education loan scheme for eligible West Bengal students).", "official_no_detail", ADM26, "Official admissions page"),
    k("fee-loans", "fees", "Education loans from banks are a common option; the university's partner banks are not listed on the pages checked.", "general_guidance", None, "General guidance"),
    # ---- Hostel ----
    k("hostel-rooms", "hostel", "Hostel rooms are AC or non-AC, with single, double or triple occupancy. Separate hostels for boys and girls. Each hostel has a warden and support team. All hostels are Wi-Fi enabled and rooms are furnished with basic necessities.", "verified", HOSTEL, "Official Hostel and Food page"),
    k("hostel-food", "hostel", "The canteen serves breakfast, lunch, high tea and supper; the weekly menu is set by the Executive Chef with the Hostel Administrative Body, with varied cuisines. There is a CCD Express café on campus.", "verified", HOSTEL, "Official Hostel and Food page"),
    k("hostel-fee", "hostel", "Official hostel fees are not published on the pages checked. Third-party portals report roughly Rs 10,500–13,500 per month (lodging + food) depending on AC/non-AC and occupancy, plus a one-time admission fee and security deposit — unverified and possibly outdated.", "secondary", None, "Third-party portals (collegebatch / collegedekho)"),
    # ---- Campus / safety / life ----
    k("campus-life", "campus", "Student life: clubs, sports and fitness, art and culture, NSS, a student counselling centre, health facilities, facilities for differently-abled students, and the AU Times magazine are listed on the official site.", "verified", HOME, "Official website navigation"),
    k("campus-safety", "campus", "Safety and welfare: a 24x7 Women Helpline (8479918015), an anti-ragging policy and committee, an Anti-Discrimination Cell for SC/ST, separate hostels with wardens, and a student counselling centre.", "verified", HOME, "Official website"),
    k("campus-visit", "campus", "The website offers 'Visit Campus' and a 'Virtual Tour'. To arrange a visit, call 1800 419 7423 or the helpdesk 9073905727.", "verified", HOME, "Official website navigation"),
    k("campus-location", "campus", "The campus is on Barasat-Barrackpore Road in North 24 Parganas, on the northern side of Kolkata.", "verified", HOME, "Official address"),
    # ---- Transport ----
    k("transport", "transport", "Official transport routes and bus fees were not found on the pages checked. Please confirm availability from your area with the helpdesk (9073905727).", "unknown", None, "Not found"),
    # ---- Placement ----
    k("placement-official", "placement", "The official site links 'Placement Statistics & Top Recruiters', 'Student Placement Records', a Placement Cell Handbook and an Internship & Placement Policy (CDC). The figures on those pages were not captured in this knowledge base, so no placement percentage or salary is stated as verified.", "official_no_detail", HOME, "Official website navigation"),
    k("placement-secondary", "placement", "Third-party portals report figures such as a 96–97% placement rate and very high 'highest packages' for 2023–24, and recruiters like TCS, Infosys, Wipro, Cognizant, Deloitte and Amazon. These numbers vary widely between portals and are unverified.", "secondary", None, "Third-party portals (Shiksha, CollegeDekho, Careers360)"),
]

# --------------------------------------------------------------------------------------------
# Scholarship Policy 2026-27 (official PDF) — structured for calculation
# --------------------------------------------------------------------------------------------
SCHOLARSHIP_POLICY: dict[str, Any] = {
    "title": "Adamas University Scholarship Policy 2026-27",
    "source_url": SCH_PDF,
    "verified_on": VERIFIED_ON,
    "applies_to": "Academic year 2026-27. The 2027-28 policy may differ — confirm before relying on it.",
    "common_rules": [
        "Percentage awards are normally split equally between the 1st and 3rd semester.",
        "Percentages are applied to the 1st-semester fee unless another base is stated.",
        "A student can hold only ONE scholarship; if eligible for several, the highest applies.",
        "Scholarships can be withdrawn for insufficient attendance, proven disciplinary charges, or any backlog.",
        "Ph.D. students are not eligible; sponsored categories S-1/S-2/S-3 are not eligible.",
        "AUAT and Early-Bird awards require fee payment by the fee deadline.",
    ],
    "merit_ug": [(95, 50), (90, 25), (85, 20), (70, 10)],
    "merit_pg": [(80, 50), (70, 25)],
    "auat": [(85, 25), (80, 15)],
    "jee_main": [(50000, 100), (100000, 50), (150000, 25)],
    "wbjee": [(900, 80), (2000, 50), (5000, 25)],
    "cat": [(80, 50), (70, 25)],
    "mat_cmat_atma": [(95, 50), (90, 25)],
    "clat": [(90, 50), (80, 25)],
    "mba_fixed": {"merit_80_external": 30000, "merit_80_internal": 40000, "merit_70_internal": 25000,
                  "auat_85_external": 30000, "auat_85_internal": 40000, "auat_80_internal": 25000},
    "no_scholarship_programmes": ["mpharm-ceutics", "mpharm-cology"],
    "other": [
        {"name": "Merit-cum-Means (free / half-free studentship)", "rule": "60%+ marks or CGPA 6.5+, and family income within the limit stated in the policy (Rs 3.0 lakh — the PDF's period wording is unclear, confirm). Up to 5% full-free and 10% half-free seats per course."},
        {"name": "Ward of Adamas University / RICE employee", "rule": "Up to 20% of fee, capped at Rs 25,000; first child; employee with 5+ years of service."},
        {"name": "Sibling of a current Adamas student", "rule": "Up to 10% of semester fee, max Rs 5,000/semester and Rs 40,000 for the programme; not for B.Pharm."},
        {"name": "Alumni of Adamas educational institutions", "rule": "50% total (25% in 1st sem + 25% in 3rd sem)."},
        {"name": "Ward of Defence / Paramilitary personnel", "rule": "Up to 10% of semester fee, capped at Rs 5,000 per semester."},
        {"name": "Outstanding sports achievers (or ward of sports achievers)", "rule": "100% of 1st-semester fee including admission fee; continuation decided by a committee; proof required."},
        {"name": "Semester topper awards", "rule": "From 2nd semester onwards for SGPA 8.5+: Rs 25,000 / 10,000 / 10,000 depending on batch size."},
        {"name": "Early Bird (2026 cycle)", "rule": "Rs 15,000 (Rs 10,000 for B.Pharm/D.Pharm) for admissions Dec 2025 – 31 Mar 2026, capped at 250 admissions. This window has closed."},
    ],
}


def search_kb(category: str | None = None, query: str | None = None, min_share: float = 0.0) -> list[dict[str, Any]]:
    out = KNOWLEDGE
    if category:
        out = [x for x in out if x["category"] == category]
    if query:
        stop = {"the", "you", "your", "have", "has", "what", "which", "how", "does", "do", "is", "are", "there", "any", "can",
                "about", "for", "and", "with", "this", "that", "adamas", "university", "tell", "me", "please", "want", "know", "will", "get"}
        words = [w.strip("?.,!") for w in query.lower().split() if len(w) > 2 and w.strip("?.,!") not in stop]
        scored = []
        for x in out:
            text = (x["information"] + " " + x["category"]).lower()
            s = sum(1 for w in words if w in text)
            if s and s >= min_share * len(words):
                scored.append((s, x))
        out = [x for _, x in sorted(scored, key=lambda t: -t[0])]
    return out
