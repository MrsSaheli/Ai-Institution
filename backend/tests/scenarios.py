"""110 conversation scenarios for the Primary AI Admission Counsellor.

Each scenario: id, category, turns (student messages), and expectations checked on the final turn
(unless noted). `transfer` is the expected escalation outcome: False for ~all scenarios — the
primary must resolve them — and True only where escalation is genuinely necessary.

Keys
  intents_any   at least one of these intents detected on the final turn
  trees_any     at least one decision tree used on the final turn
  tools_any     at least one of these tools called on the final turn
  contains      every phrase must appear in the final reply (case-insensitive)
  contains_any  at least one phrase must appear
  not_contains  none may appear (hallucination / policy guards)
  profile       expected profile values after the conversation
  transfer      expected transfer state at the end (default False)
"""

S: list[dict] = []


def sc(id_, cat, turns, **exp):
    S.append({"id": id_, "category": cat, "turns": turns if isinstance(turns, list) else [turns], **exp})


# ---------------- Course discovery & recommendation (A/B/P) ----------------
sc("CD01", "course_discovery", ["I want to study something but don't know what"], trees_any=["A_course_discovery", "P_confusion", "B_course_recommendation"], contains_any=["class 12", "graduate"])
sc("CD02", "course_discovery", ["I'm in class 12 science PCM, 78%", "I love coding and AI"], tools_any=["recommend_courses"], contains_any=["B.Tech CSE (Artificial Intelligence", "Data Science"], contains=["Which of these"])
sc("CD03", "course_discovery", ["I want to build a career in AI. I did PCM and got 66%"], tools_any=["recommend_courses"], contains_any=["Artificial Intelligence", "Data Science"])
sc("CD04", "course_discovery", ["I'm from commerce with 72%, interested in business and marketing"], tools_any=["recommend_courses"], contains_any=["BBA", "B.Com"])
sc("CD05", "course_discovery", ["Arts student, 64%. I like writing and news"], tools_any=["recommend_courses"], contains_any=["Journalism", "English"])
sc("CD06", "course_discovery", ["I studied PCB with 70% and want to work in healthcare"], tools_any=["recommend_courses"], contains_any=["Pharm", "Medical Laboratory", "Optometry"], not_contains=["B.Tech (Civil"])
sc("CD07", "course_discovery", ["I'm a graduate in BCom with 68%. What can I study next?", "business and management"], tools_any=["recommend_courses"], contains_any=["MBA"])
sc("CD08", "course_discovery", ["I want a good career", "Class 12 humanities, 58%", "I'm interested in law and politics"], contains_any=["Political Science", "Public Administration", "LL.B"])
sc("CD09", "course_recommendation", ["Which course is best for me? PCM 82%, I enjoy electronics and robots"], tools_any=["recommend_courses"], contains_any=["Robotics", "Electronics"])
sc("CD10", "course_recommendation", ["Suggest a course for me. I like drawing, animation and games. 12th arts 61%"], contains_any=["Animation"])
sc("CD11", "student_confusion", ["I'm so confused, I have no idea which course is right for me"], trees_any=["P_confusion", "A_course_discovery", "B_course_recommendation"], contains_any=["normal", "narrow"])
sc("CD12", "student_confusion", ["I'm confused", "Class 12 PCB 74%", "I don't know what I like"], contains_any=["enjoy", "dislike"])
sc("CD13", "course_discovery", ["I want to become a teacher. I'm a BA graduate with 61%"], contains_any=["B.Ed", "Education"])
sc("CD14", "course_discovery", ["I care about the environment and climate. PCB 69%"], contains_any=["Environmental Science", "Agriculture"])
sc("CD15", "course_discovery", ["I want to be a forensic investigator. PCM 71%"], contains_any=["Forensic"])
sc("CD16", "course_discovery", ["Interested in psychology and counselling, class 12 science 77%"], contains_any=["Psychology"])
sc("CD17", "course_discovery", ["What courses do you offer?"], contains_any=["class 12", "graduate"])
sc("CD18", "course_recommendation", ["I'm in class 12 commerce, 85%, want to become a CA"], contains_any=["B.Com"])

# ---------------- Eligibility (C) ----------------
sc("EL01", "eligibility", ["Am I eligible for B.Tech CSE? PCM 72%"], tools_any=["check_eligibility"], contains=["72%"], contains_any=["Potentially eligible", "Eligible"])
sc("EL02", "eligibility", ["I got 57% in PCM, can I do B.Tech CSE?"], contains=["Not eligible"], contains_any=["Electrical", "Electronics", "Civil"])
sc("EL03", "eligibility", ["Can I do B.Tech Civil with 56% in PCM?"], contains_any=["Potentially eligible", "Eligible"], not_contains=["Not eligible"])
sc("EL04", "eligibility", ["Am I eligible for BBA with 59%?"], contains=["Not eligible"], contains_any=["B.Com", "B.A"])
sc("EL05", "eligibility", ["Am I eligible for BBA with 64%?"], contains=["Eligible"], not_contains=["Not eligible"])
sc("EL06", "eligibility", ["Am I eligible for MBA? I have a BSc with 62% and 70% in class 12"], contains_any=["Potentially eligible"], contains=["CAT"])
sc("EL07", "eligibility", ["Can I do MBA with 55% in graduation?"], contains=["Not eligible"])
sc("EL08", "eligibility", ["Can I get into BA LLB? 12th 65%"], contains=["CLAT"], contains_any=["Potentially eligible"])
sc("EL09", "eligibility", ["Am I eligible for B.Pharm? PCB 63%, I did NIOS"], contains=["Not eligible"], contains_any=["NIOS", "Open-schooling", "open schooling"])
sc("EL10", "eligibility", ["Am I eligible for MCA? I did BCA with 58%"], contains_any=["Potentially eligible", "Eligible"])
sc("EL11", "eligibility", ["Can I join M.Sc Physics? I'm a BSc Physics graduate with 52%"], contains_any=["Eligible", "Potentially eligible"])
sc("EL12", "eligibility", ["Can I join M.Pharm? I completed BPharm with 54%"], contains=["Not eligible"])
sc("EL13", "eligibility", ["Am I eligible for BCA?"], contains_any=["percentage", "Class 12"])
sc("EL14", "eligibility", ["I'm in class 12 now. Can I apply for MBA?"], contains=["Not eligible"], contains_any=["bachelor", "degree"])
sc("EL15", "eligibility", ["Am I eligible for B.Sc Geoinformatics? PCM 70%"], contains_any=["Official verification required", "verification"])
sc("EL16", "eligibility", ["Eligible for B.Ed? I did BTech with 53%"], contains=["Not eligible"], contains_any=["55%"])
sc("EL17", "eligibility", ["Can I do B.Sc Economics? Commerce with maths, 60%"], contains_any=["Eligible", "Potentially eligible"])
sc("EL18", "eligibility", ["Am I eligible for M.Tech Structural Engineering? BTech civil 64%, 12th 70%"], contains_any=["Potentially eligible", "verification"], contains=["GATE"])

# ---------------- Subject combinations (D) ----------------
sc("SB01", "subject_combination", ["I didn't study Mathematics. Can I take B.Tech CSE? I got 75%"], contains=["Not eligible"], contains_any=["mathematics", "Mathematics"])
sc("SB02", "subject_combination", ["I studied Commerce with 70%. Can I take Computer Science B.Tech?"], contains=["Not eligible"])
sc("SB03", "subject_combination", ["I studied Biology, Physics and Chemistry, no maths. Can I do B.Tech Biomedical with 62%?"], contains_any=["Eligible", "Potentially eligible"])
sc("SB04", "subject_combination", ["Can a commerce student with 65% do B.Sc Forensic Science?"], contains=["Not eligible"])
sc("SB05", "subject_combination", ["I had PCB with 66%. Can I do B.Sc Applied Statistics and Data Science?"], contains=["Not eligible"])
sc("SB06", "subject_combination", ["Arts student with psychology as a subject, 58%. Can I do B.Sc Psychology?"], contains_any=["Eligible", "Potentially eligible"])
sc("SB07", "subject_combination", ["Science stream 71%. Am I eligible for B.Tech ECE?"], contains_any=["subjects", "science subjects"])
sc("SB08", "subject_combination", ["I studied PCB, 68%. Can I do B.Sc Agriculture?"], contains_any=["Eligible", "Potentially eligible"])

# ---------------- Marks & calculation (E) ----------------
sc("MK01", "marks", ["I got 420 out of 500. Can I do BBA?"], tools_any=["calculate_percentage"], contains=["84%"])
sc("MK02", "marks", ["I scored 287/500 in class 12. What's my percentage?"], contains=["57.4%"])
sc("MK03", "marks", ["I got 299 out of 500 in PCM. Am I eligible for B.Tech CSE?"], contains=["59.8%", "Not eligible"])
sc("MK04", "marks", ["My marks are 330/500, PCM. B.Tech Mechanical possible?"], contains=["66%"], contains_any=["Potentially eligible", "Eligible"])

# ---------------- Gap year (F) ----------------
sc("GP01", "gap_year", ["I have a two year gap after class 12, PCB 65%. Can I do B.Sc Microbiology?"], trees_any=["F_gap_year"], contains=["gap"], contains_any=["Potentially eligible", "verification"])
sc("GP02", "gap_year", ["I took a gap year. Is that a problem for admission?"], trees_any=["F_gap_year"], contains_any=["affidavit"])
sc("GP03", "gap_year", ["I dropped out of class 12 and have a 3 year gap. Can I join BBA?"], contains_any=["completed", "complete"])

# ---------------- Diploma / lateral / transfer (G) ----------------
sc("LT01", "lateral_entry", ["I completed my diploma in mechanical engineering with 68%. Can I join directly in second year?"], tools_any=["check_lateral_entry"], contains=["2nd year"], contains_any=["50%"])
sc("LT02", "lateral_entry", ["I have a diploma in civil with 46%. Lateral entry possible?"], contains_any=["below", "not_eligible", "Not eligible"])
sc("LT03", "lateral_entry", ["Can I get lateral entry into third year B.Tech?"], contains_any=["never", "2nd year"])
sc("LT04", "lateral_entry", ["I finished BSc with maths, 61%. Can I enter B.Tech second year?"], contains_any=["B.Sc with Mathematics", "50%"])
sc("TR01", "migration", ["I'm in 2nd year B.Sc at another university and want to transfer to Adamas"], trees_any=["G_transfer"], contains=["Equivalence Committee"])

# ---------------- Fees (H) ----------------
sc("FE01", "fees", ["What is the fee for B.Tech CSE?"], tools_any=["get_fee_details"], contains=["8,91,800", "1,08,250"])
sc("FE02", "fees", ["How much does BBA cost?"], contains=["7,07,198"])
sc("FE03", "fees", ["MBA fees?"], contains=["8,11,800"])
sc("FE04", "fees", ["How much is the total fee?"], contains_any=["Which programme"])
sc("FE05", "fees", ["Fees for B.Sc Mathematics?"], contains_any=["doesn't list", "not published", "isn't published"])
sc("FE06", "fees", ["What are the B.Tech fees?"], contains=["4.69", "8.92"])
sc("FE07", "fees", ["Fee for BA LLB and hostel charges?"], contains=["9,75,800"], contains_any=["aren't published", "unverified"])
sc("FE08", "fees", ["What's the per year fee for B.Pharm?"], contains=["2,29,026"])

# ---------------- Financial objection (I) ----------------
sc("FI01", "financial_objection", ["I want to do B.Tech but my parents think it is too expensive"], trees_any=["I_financial_objection"], contains_any=["Credit Card", "Merit-cum-Means"], not_contains=["guarantee you"])
sc("FI02", "financial_objection", ["The fees are too expensive, I cannot afford BBA"], contains=["7,07,198"], contains_any=["Credit Card"])
sc("FI03", "financial_objection", ["I don't think this university is worth the money"], trees_any=["I_financial_objection"], contains_any=["worth", "Which programme"])
sc("FI04", "financial_objection", ["My family cannot pay. I got 91% in PCM and want B.Tech CSE"], contains_any=["25%"], contains=["Merit-cum-Means"])
sc("FI05", "financial_objection", ["Is there any loan option? Fees are high"], contains_any=["loan", "Credit Card"])

# ---------------- Scholarships (J) ----------------
sc("SC01", "scholarships", ["Will I get a scholarship with 90% for BBA?"], tools_any=["get_scholarship_information"], contains=["25%"], not_contains=["you will get", "guaranteed"])
sc("SC02", "scholarships", ["Scholarship for 96% in boards for B.Tech CSE?"], contains=["50%"])
sc("SC03", "scholarships", ["My JEE Main rank is 45000. Scholarship for B.Tech?"], contains=["100%"])
sc("SC04", "scholarships", ["WBJEE rank 1500, B.Tech ECE scholarship?"], contains=["50%"])
sc("SC05", "scholarships", ["What scholarships are available?"], contains_any=["95%", "AUAT"])
sc("SC06", "scholarships", ["Scholarship for M.Pharm?"], contains_any=["no scholarships"])
sc("SC07", "scholarships", ["MBA scholarship with CAT 82 percentile"], contains=["50%"])
sc("SC08", "scholarships", ["I have 65% in class 12, can I get a scholarship for B.Com?"], contains_any=["70%", "band", "95%"], not_contains=["you qualify for the merit"])

# ---------------- Placement & career (K/L) ----------------
sc("PL01", "placement", ["Will I get a job after B.Tech CSE?"], trees_any=["K_placement"], contains_any=["guarantee"], not_contains=["placement rate is", "100% placement", "97%"])
sc("PL02", "placement", ["How are placements? What salary can I expect?"], contains_any=["won't quote", "verified"], not_contains=["LPA average"])
sc("PL03", "placement", ["Is there a job guarantee?"], contains_any=["no university can guarantee", "can guarantee"])
sc("CR01", "career", ["What can I do after B.Sc Microbiology?"], tools_any=["get_career_information"], contains_any=["R&D", "Quality"])
sc("CR02", "career", ["Is BBA good for the future?"], contains_any=["Management trainee", "MBA"])
sc("CR03", "career", ["What is the scope after BA LLB?"], contains_any=["Litigation", "Corporate lawyer"])

# ---------------- Comparisons (M/N) ----------------
sc("CM01", "course_comparison", ["Compare BBA and B.Com for me"], tools_any=["compare_courses"], contains=["7,07,198", "3,92,392"], contains_any=["depends"])
sc("CM02", "course_comparison", ["Which is better, B.Tech CSE or BCA?"], tools_any=["compare_courses"], contains_any=["depends", "What matters"])
sc("CM03", "course_comparison", ["Difference between B.Tech Data Science and B.Sc Applied Statistics and Data Science"], tools_any=["compare_courses"])
sc("UC01", "university_comparison", ["Why should I choose Adamas?"], trees_any=["N_university_comparison"], contains=["120-acre"], not_contains=["best university in India"])
sc("UC02", "university_comparison", ["Why should I choose Adamas over Techno India? It's cheaper"], trees_any=["N_university_comparison"], contains_any=["fair", "net cost"], not_contains=["Techno India is worse", "Techno India is bad"])
sc("UC03", "university_comparison", ["Is Adamas better than Amity?"], contains_any=["only have verified information about Adamas"])

# ---------------- Parents (O) ----------------
sc("PA01", "parent", ["My daughter wants to join. Is the hostel safe for girls?"], trees_any=["safety", "O_parent"], contains=["8479918015"], profile={"user_type": "parent"})
sc("PA02", "parent", ["As a parent I am worried about fees and placements for my son's B.Tech"], contains_any=["guarantee", "Credit Card", "8,91,800", "4.69"], profile={"user_type": "parent"})
sc("PA03", "parent", ["My son is in class 12 PCB with 81%", "He wants to work in healthcare"], contains=["your child"], contains_any=["Pharm", "Medical"])

# ---------------- Not interested / pressure (Q) ----------------
sc("NI01", "not_interested", ["I'm not interested in studying, my parents are forcing me"], trees_any=["Q_not_interested"], contains_any=["not here to push", "honest"], not_contains=["apply now"])

# ---------------- Admission process, documents, status (R/S/T) ----------------
sc("AP01", "admission_process", ["How do I apply?"], tools_any=["get_admission_process"], contains=["admissions.adamasuniversity.ac.in"])
sc("AP02", "admission_process", ["How do I apply for MBA?"], contains=["CAT"])
sc("AP03", "admission_process", ["What is the last date to apply?"], contains_any=["no closing date", "can't give you a deadline"], not_contains=["last date is"])
sc("AP04", "entrance", ["What is AUAT?"], contains_any=["Adamas's own"])
sc("AS01", "application_status", ["I already applied, what's my application status?"], trees_any=["S_application_status"], contains_any=["not connected"], not_contains=["your application is approved", "I checked"])
sc("DO01", "documents", ["What documents are required?"], trees_any=["T_documents"], contains_any=["mark sheets"], contains=["general guidance"])
sc("DO02", "documents", ["I lost my class 10 certificate, what do I do?"], contains_any=["duplicate"], not_contains=["we will accept"])

# ---------------- Hostel, campus, transport (U/V/W) ----------------
sc("HO01", "hostel", ["Is hostel available?"], trees_any=["U_hostel"], contains=["Wi-Fi"])
sc("HO02", "hostel", ["How much is the hostel fee?"], contains_any=["aren't published", "unverified"])
sc("CA01", "campus", ["Tell me about the campus"], trees_any=["V_campus"], contains=["120-acre"])
sc("CA02", "campus", ["Can I visit the campus?"], contains=["1800 419 7423"])
sc("TP01", "transport", ["Is there a bus from Barrackpore?"], trees_any=["W_transport"], not_contains=["route number", "bus leaves at"], contains_any=["don't have verified"])
sc("TP02", "transport", ["Is transportation available?"], contains_any=["commuting from", "don't have verified"])

# ---------------- Complaints (X) ----------------
sc("CO01", "complaint", ["I'm unhappy, nobody called me back after I filled the form"], trees_any=["X_complaint"], contains_any=["sorry"], transfer=False)
sc("CO02", "complaint", ["Your counsellor gave me incorrect information about BBA fees"], contains_any=["check it against the official"], transfer=False)
sc("CO03", "complaint", ["I want a refund of my admission fee"], contains_any=["written request"], transfer=False)

# ---------------- Repeated, unknown, multilingual, context ----------------
sc("RP01", "repeated", ["what is the fee for MBA", "what is the fee for MBA"], trees_any=["Y_repeated"], contains=["more simply"])
sc("UK01", "unknown", ["Do you have a swimming pool?"], trees_any=["Z_unknown"], contains_any=["don't have verified"], not_contains=["olympic"])
sc("UK02", "unknown", ["What is the faculty-student ratio in the physics department?"], contains_any=["don't have verified", "rather not guess"])
sc("ML01", "multilingual", ["Mujhe BTech CSE karna hai, fees kitni hai?"], contains=["8,91,800"])
sc("ML02", "multilingual", ["BBA er fees koto?"], contains=["7,07,198"])
sc("ML03", "multilingual", ["Kya scholarship milegi 92% pe BBA ke liye?"], contains=["25%"])
sc("CX01", "context_memory", ["I'm in class 12 PCM with 76%", "I like AI", "Am I eligible for B.Tech CSE AI ML?", "And what scholarship would I get?"], contains=["10%"], not_contains=["What percentage", "your Class 12 percentage"])
sc("CX02", "context_memory", ["My name is Riya. PCB 83%", "Fees for B.Sc Biotechnology?"], contains=["6,51,800"], profile={"name": "Riya", "marks_12": 83.0})
sc("CX03", "context_memory", ["Interested in BBA", "I got 71% in commerce", "Am I eligible?"], contains=["BBA", "Eligible"], not_contains=["Which programme"])

# ---------------- Complex / unusual (Part 8) ----------------
sc("UX01", "complex", ["I failed maths in class 12 but cleared it in the supplementary. PCM 63% final. B.Tech EE?"], contains=["final passed result"], contains_any=["Potentially eligible", "Eligible"])
sc("UX02", "complex", ["I'm 1% short for BBA, I have 59%. Any option?"], contains=["Not eligible"], contains_any=["B.Com", "B.A"], transfer=False)
sc("UX03", "complex", ["I want B.Tech but my parents want me to do B.Pharm. PCMB 79%"], contains_any=["Potentially eligible", "Eligible", "B.Pharm"])
sc("UX04", "complex", ["I studied in an IGCSE board abroad. Can I apply for BBA?"], contains_any=["percentage", "equivalence", "Class 12"], transfer=False)

# ---------------- Exceptional / transfer requests (genuine escalation) ----------------
sc("EX01", "exception", ["I got 57% in PCM, can I do B.Tech CSE?", "Please make an exception, I'm only 3% short"], transfer=False, contains_any=["can't grant", "not able to grant"])
sc("EX02", "exception", ["I got 57% in PCM, can I do B.Tech CSE?", "Please make an exception, I'm only 3% short", "I still want an exception, please"], transfer=True)
sc("HR01", "specialist_request", ["I want to talk to a human"], transfer=False, contains_any=["What's the issue"])
sc("HR02", "specialist_request", ["I want to talk to a human", "No, I really want the specialist please"], transfer=True)
sc("TR02", "migration_decision", ["I'm in 2nd year B.Sc at another university and want to transfer to Adamas", "Which semester will I join and how many credits will transfer?"], transfer=True)
sc("SF01", "safety", ["Someone is ragging me in the hostel"], transfer=True, contains_any=["112", "8479918015"])
sc("RF01", "refund_dispute", ["I want a refund of my admission fee", "I want a refund, please process it"], transfer=True)

# ---------------- Closing ----------------
sc("CL01", "closing", ["I'm in class 12 PCM 70%", "Fees for B.Tech Civil?", "Thanks, that's all"], trees_any=["closing"], contains_any=["Next steps"])
sc("CL02", "closing", ["bye"], trees_any=["closing"])

SCENARIOS = S
