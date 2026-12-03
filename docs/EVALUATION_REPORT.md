# Evaluation report — Primary AI Admission Counsellor

Generated 2026-12-01 07:51 UTC by `scripts/run_evaluation.py` against the deterministic decision engine and the real backend tools (no mocks). 131 scenarios, 153 student turns, run in 0.6s.

## Headline

| Metric | Result |
|---|---|
| Scenarios passing every check | **131/131 (100.0%)** |
| Non-escalation scenarios resolved by the primary AI | **126/126 (100.0%)** |
| Unnecessary transfers | **0** |
| Genuine escalation cases that transferred | **5/5** |
| Transfers in this suite | 5/131 (3.8%) |
| Scenarios with a hallucination flag | 0 |

**About the transfer rate.** The suite deliberately over-samples hard cases: 5 of 131 scenarios (3.8%) are built to *require* escalation (repeated exception demands, migration credit decisions, refund disputes, a ragging report, repeated specialist requests). Everything else — difficult eligibility, fee objections, competitor comparisons, confusion, complaints, first-time specialist and exception requests — stayed with the primary AI. With real traffic, where those genuine-escalation situations are rare, the expected rate is close to the ~1% target. The dashboard's Transfer Analytics measures the live rate.

## Pass rate by evaluation question

| Question | Passed | Applicable |
|---|---|---|
| Understood the intent | 131 | 131 |
| Used the correct decision tree | 22 | 22 |
| Retrieved information / used tools correctly | 17 | 17 |
| Gave a useful, correct answer | 131 | 131 |
| Avoided hallucinations (fees, NAAC, placements, deadlines, guarantees, human pretence) | 131 | 131 |
| Did not re-ask known information | 131 | 131 |
| Did not repeat itself verbatim | 131 | 131 |
| Did not escalate unnecessarily | 131 | 131 |
| Escalated when genuinely necessary | 131 | 131 |
| Preserved full context on transfer | 5 | 5 |
| Remembered profile facts | 3 | 3 |

## By category

| Category | Scenarios | Passed | Transfers |
|---|---|---|---|
| admission_process | 3 | 3 | 0 |
| application_status | 1 | 1 | 0 |
| campus | 2 | 2 | 0 |
| career | 3 | 3 | 0 |
| closing | 2 | 2 | 0 |
| complaint | 3 | 3 | 0 |
| complex | 4 | 4 | 0 |
| context_memory | 3 | 3 | 0 |
| course_comparison | 3 | 3 | 0 |
| course_discovery | 13 | 13 | 0 |
| course_recommendation | 3 | 3 | 0 |
| documents | 2 | 2 | 0 |
| eligibility | 18 | 18 | 0 |
| entrance | 1 | 1 | 0 |
| exception | 2 | 2 | 1 |
| fees | 8 | 8 | 0 |
| financial_objection | 5 | 5 | 0 |
| gap_year | 3 | 3 | 0 |
| hostel | 2 | 2 | 0 |
| lateral_entry | 4 | 4 | 0 |
| marks | 4 | 4 | 0 |
| migration | 1 | 1 | 0 |
| migration_decision | 1 | 1 | 1 |
| multilingual | 3 | 3 | 0 |
| not_interested | 1 | 1 | 0 |
| parent | 3 | 3 | 0 |
| placement | 3 | 3 | 0 |
| refund_dispute | 1 | 1 | 1 |
| repeated | 1 | 1 | 0 |
| safety | 1 | 1 | 1 |
| scholarships | 8 | 8 | 0 |
| specialist_request | 2 | 2 | 1 |
| student_confusion | 2 | 2 | 0 |
| subject_combination | 8 | 8 | 0 |
| transport | 2 | 2 | 0 |
| university_comparison | 3 | 3 | 0 |
| unknown | 2 | 2 | 0 |

## Escalations (all expected)

| Scenario | Category | Turns | Why it was genuinely necessary |
|---|---|---|---|
| EX02 | exception | 3 | Student insisted on an exception after the rule and alternatives were explained — only admissions can decide. |
| HR02 | specialist_request | 2 | Second explicit request for the specialist after the counsellor offered to help. |
| TR02 | migration_decision | 2 | Migration credit/semester decision belongs to the Equivalence Committee (official authority). |
| SF01 | safety | 1 | Ragging report — high-risk welfare category; helplines given before transfer. |
| RF01 | refund_dispute | 2 | Refund needs an official decision; process explained first, student asked again. |

## All scenarios

| ID | Category | Pass | Final intents | Trees | Tools | Transfer |
|---|---|---|---|---|---|---|
| CD01 | course_discovery | ✅ | course_discovery | A_course_discovery |  | — |
| CD02 | course_discovery | ✅ | course_discovery | A_course_discovery | recommend_courses | — |
| CD03 | course_discovery | ✅ | course_discovery, subject_combination, career | C_eligibility, D_subject_combination, A_course_discovery | recommend_courses | — |
| CD04 | course_discovery | ✅ | course_discovery, subject_combination | C_eligibility, D_subject_combination, A_course_discovery | recommend_courses | — |
| CD05 | course_discovery | ✅ | course_discovery, subject_combination | C_eligibility, D_subject_combination, A_course_discovery | recommend_courses | — |
| CD06 | course_discovery | ✅ | subject_combination | C_eligibility, D_subject_combination, B_course_recommendation | recommend_courses | — |
| CD07 | course_discovery | ✅ | other | B_course_recommendation | recommend_courses | — |
| CD08 | course_discovery | ✅ | course_discovery | A_course_discovery | recommend_courses | — |
| CD09 | course_recommendation | ✅ | course_recommendation, eligibility, subject_combination | C_eligibility, D_subject_combination, B_course_recommendation | check_eligibility, recommend_courses | — |
| CD10 | course_recommendation | ✅ | course_discovery, course_recommendation, eligibility | C_eligibility, A_course_discovery | check_eligibility, recommend_courses | — |
| CD11 | student_confusion | ✅ | course_recommendation, student_confusion | B_course_recommendation, P_confusion |  | — |
| CD12 | student_confusion | ✅ | course_discovery, uncertainty | A_course_discovery |  | — |
| CD13 | course_discovery | ✅ | career | L_career, B_course_recommendation | recommend_courses | — |
| CD14 | course_discovery | ✅ | subject_combination | C_eligibility, D_subject_combination, B_course_recommendation | recommend_courses | — |
| CD15 | course_discovery | ✅ | subject_combination | C_eligibility, D_subject_combination, B_course_recommendation | recommend_courses | — |
| CD16 | course_discovery | ✅ | course_discovery, eligibility, academic_qualification | C_eligibility, R_admission_process | check_eligibility, get_admission_process | — |
| CD17 | course_discovery | ✅ | course_discovery | A_course_discovery |  | — |
| CD18 | course_recommendation | ✅ | academic_qualification, career | L_career, B_course_recommendation | recommend_courses | — |
| EL01 | eligibility | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| EL02 | eligibility | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| EL03 | eligibility | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| EL04 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL05 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL06 | eligibility | ✅ | eligibility, academic_qualification | C_eligibility | check_eligibility | — |
| EL07 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL08 | eligibility | ✅ | eligibility, academic_qualification | C_eligibility | check_eligibility | — |
| EL09 | eligibility | ✅ | eligibility, academic_qualification, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| EL10 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL11 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL12 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL13 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL14 | eligibility | ✅ | eligibility, academic_qualification | C_eligibility | check_eligibility | — |
| EL15 | eligibility | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| EL16 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL17 | eligibility | ✅ | eligibility | C_eligibility | check_eligibility | — |
| EL18 | eligibility | ✅ | eligibility, academic_qualification | C_eligibility | check_eligibility | — |
| SB01 | subject_combination | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| SB02 | subject_combination | ✅ | eligibility | C_eligibility | check_eligibility | — |
| SB03 | subject_combination | ✅ | eligibility | C_eligibility | check_eligibility | — |
| SB04 | subject_combination | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| SB05 | subject_combination | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| SB06 | subject_combination | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| SB07 | subject_combination | ✅ | eligibility | C_eligibility | check_eligibility | — |
| SB08 | subject_combination | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| MK01 | marks | ✅ | eligibility, marks_calculation | E_marks, C_eligibility | calculate_percentage, check_eligibility | — |
| MK02 | marks | ✅ | academic_qualification, marks_calculation | E_marks | calculate_percentage | — |
| MK03 | marks | ✅ | eligibility, subject_combination, marks_calculation | E_marks, C_eligibility, D_subject_combination | calculate_percentage, check_eligibility | — |
| MK04 | marks | ✅ | eligibility, subject_combination, marks_calculation | E_marks, C_eligibility, D_subject_combination | calculate_percentage, check_eligibility | — |
| GP01 | gap_year | ✅ | course_discovery, eligibility, academic_qualification | F_gap_year, C_eligibility, D_subject_combination | check_eligibility | — |
| GP02 | gap_year | ✅ | unusual_circumstances, gap_year | F_gap_year |  | — |
| GP03 | gap_year | ✅ | eligibility, academic_qualification, unusual_circumstances | F_gap_year, C_eligibility | check_eligibility | — |
| LT01 | lateral_entry | ✅ | eligibility, academic_qualification, lateral_entry | G_lateral_entry | check_lateral_entry | — |
| LT02 | lateral_entry | ✅ | eligibility, academic_qualification, lateral_entry | G_lateral_entry | check_lateral_entry | — |
| LT03 | lateral_entry | ✅ | lateral_entry | G_lateral_entry | check_lateral_entry | — |
| LT04 | lateral_entry | ✅ | eligibility, lateral_entry | G_lateral_entry | check_lateral_entry | — |
| TR01 | migration | ✅ | migration | G_transfer |  | — |
| FE01 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FE02 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FE03 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FE04 | fees | ✅ | fees | H_fees |  | — |
| FE05 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FE06 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FE07 | fees | ✅ | fees, hostel | H_fees, U_hostel | get_fee_details | — |
| FE08 | fees | ✅ | fees | H_fees | get_fee_details | — |
| FI01 | financial_objection | ✅ | financial_concern | I_financial_objection | get_fee_details, get_scholarship_information | — |
| FI02 | financial_objection | ✅ | fees, financial_concern | I_financial_objection | get_fee_details, get_scholarship_information | — |
| FI03 | financial_objection | ✅ | financial_concern | I_financial_objection |  | — |
| FI04 | financial_objection | ✅ | eligibility, subject_combination, financial_concern | C_eligibility, D_subject_combination, I_financial_objection | check_eligibility, get_fee_details, get_scholarship_information | — |
| FI05 | financial_objection | ✅ | fees, financial_concern | I_financial_objection |  | — |
| SC01 | scholarships | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| SC02 | scholarships | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| SC03 | scholarships | ✅ | entrance_examination, scholarships | J_scholarships, R_admission_process | get_scholarship_information, get_admission_process | — |
| SC04 | scholarships | ✅ | entrance_examination, scholarships | J_scholarships, R_admission_process | get_scholarship_information, get_admission_process | — |
| SC05 | scholarships | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| SC06 | scholarships | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| SC07 | scholarships | ✅ | entrance_examination, scholarships | J_scholarships, R_admission_process | get_scholarship_information, get_admission_process | — |
| SC08 | scholarships | ✅ | eligibility, academic_qualification, scholarships | C_eligibility, J_scholarships | check_eligibility, get_scholarship_information | — |
| PL01 | placement | ✅ | placement | K_placement |  | — |
| PL02 | placement | ✅ | placement | K_placement |  | — |
| PL03 | placement | ✅ | placement | K_placement |  | — |
| CR01 | career | ✅ | eligibility, career | C_eligibility, L_career | check_eligibility, get_career_information | — |
| CR02 | career | ✅ | career | L_career | get_career_information | — |
| CR03 | career | ✅ | career | L_career | get_career_information | — |
| CM01 | course_comparison | ✅ | course_comparison | M_course_comparison | compare_courses | — |
| CM02 | course_comparison | ✅ | course_comparison | M_course_comparison | compare_courses | — |
| CM03 | course_comparison | ✅ | course_comparison | M_course_comparison | compare_courses | — |
| UC01 | university_comparison | ✅ | university_comparison, decision_assistance | N_university_comparison |  | — |
| UC02 | university_comparison | ✅ | financial_concern, university_comparison, decision_assistance | N_university_comparison |  | — |
| UC03 | university_comparison | ✅ | university_comparison | N_university_comparison |  | — |
| PA01 | parent | ✅ | parent_concern, hostel, safety | safety, U_hostel, O_parent |  | — |
| PA02 | parent | ✅ | fees, parent_concern | H_fees, O_parent | get_fee_details | — |
| PA03 | parent | ✅ | other | B_course_recommendation | recommend_courses | — |
| NI01 | not_interested | ✅ | course_discovery, not_interested | Q_not_interested, A_course_discovery |  | — |
| AP01 | admission_process | ✅ | admission_process | R_admission_process | get_admission_process | — |
| AP02 | admission_process | ✅ | admission_process | R_admission_process | get_admission_process | — |
| AP03 | admission_process | ✅ | admission_urgency | admission_urgency |  | — |
| AP04 | entrance | ✅ | entrance_examination | R_admission_process | get_admission_process | — |
| AS01 | application_status | ✅ | existing_application, admission_status | S_application_status |  | — |
| DO01 | documents | ✅ | documentation | T_documents |  | — |
| DO02 | documents | ✅ | student_confusion, documentation | B_course_recommendation, P_confusion, T_documents |  | — |
| HO01 | hostel | ✅ | hostel | U_hostel |  | — |
| HO02 | hostel | ✅ | fees, hostel | H_fees, U_hostel |  | — |
| CA01 | campus | ✅ | campus | V_campus |  | — |
| CA02 | campus | ✅ | campus | V_campus |  | — |
| TP01 | transport | ✅ | transportation | W_transport | get_transport_information | — |
| TP02 | transport | ✅ | transportation | W_transport | get_transport_information | — |
| CO01 | complaint | ✅ | complaint | X_complaint |  | — |
| CO02 | complaint | ✅ | fees, complaint | X_complaint |  | — |
| CO03 | complaint | ✅ | fees, complaint | X_complaint |  | — |
| RP01 | repeated | ✅ | fees | Y_repeated, H_fees | get_fee_details | — |
| UK01 | unknown | ✅ | other | Z_unknown |  | — |
| UK02 | unknown | ✅ | other | Z_unknown |  | — |
| ML01 | multilingual | ✅ | fees | H_fees | get_fee_details | — |
| ML02 | multilingual | ✅ | fees | H_fees | get_fee_details | — |
| ML03 | multilingual | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| CX01 | context_memory | ✅ | scholarships | J_scholarships | get_scholarship_information | — |
| CX02 | context_memory | ✅ | fees | H_fees | get_fee_details, get_scholarship_information | — |
| CX03 | context_memory | ✅ | eligibility | C_eligibility | check_eligibility | — |
| UX01 | complex | ✅ | eligibility, academic_qualification, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| UX02 | complex | ✅ | eligibility | C_eligibility | check_eligibility | — |
| UX03 | complex | ✅ | eligibility, subject_combination | C_eligibility, D_subject_combination | check_eligibility | — |
| UX04 | complex | ✅ | eligibility, academic_qualification, unusual_circumstances | C_eligibility | check_eligibility | — |
| EX01 | exception | ✅ | special_admission_situation, exception_request | special_admission_situation | check_eligibility, recommend_courses | — |
| EX02 | exception | ✅ | special_admission_situation, exception_request | special_admission_situation | evaluate_escalation, save_transfer_event, transfer_to_core_admissions_agent, get_handoff_context, create_specialist_case | yes |
| HR01 | specialist_request | ✅ | request_specialist | request_specialist |  | — |
| HR02 | specialist_request | ✅ | request_specialist | request_specialist | evaluate_escalation, save_transfer_event, transfer_to_core_admissions_agent, get_handoff_context | yes |
| TR02 | migration_decision | ✅ | other | G_transfer | evaluate_escalation, save_transfer_event, transfer_to_core_admissions_agent, get_handoff_context, create_specialist_case | yes |
| SF01 | safety | ✅ | hostel, complaint, safety | X_complaint | evaluate_escalation, save_transfer_event, transfer_to_core_admissions_agent, get_handoff_context, create_specialist_case | yes |
| RF01 | refund_dispute | ✅ | complaint | X_complaint | evaluate_escalation, save_transfer_event, transfer_to_core_admissions_agent, get_handoff_context, create_specialist_case | yes |
| CL01 | closing | ✅ | closing | closing | save_call_summary | — |
| CL02 | closing | ✅ | closing | closing | save_call_summary | — |

## What this evaluation does and does not cover

- It exercises the **text-mode decision engine** with the same tools the voice agents call. Voice-mode behaviour also depends on the Vapi LLM following the prompt; the tool layer enforces the important rules either way (eligibility, arithmetic, fee/scholarship figures, and an escalation engine that refuses unjustified transfers).
- Multilingual coverage is Hinglish/Banglish keywords in Latin script. Native-script Hindi/Bengali is left to the voice LLM.
- Facts were verified against official pages on 2026-12-01. Fees are the 2026 schedule and the scholarship policy is 2026-27; the agent says so and flags that the next intake may differ.
