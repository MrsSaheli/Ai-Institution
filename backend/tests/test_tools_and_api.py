import json

from fastapi.testclient import TestClient

from app.engine import eligibility as E
from app.engine import finance as F
from app.engine.memory import new_session
from app.main import app
from app.tools import registry as T

client = TestClient(app)


def vapi_call(call_id, name, args, assistant=None):
    msg = {"type": "tool-calls", "call": {"id": call_id}, "toolCallList": [{"id": f"tc-{name}", "function": {"name": name, "arguments": json.dumps(args)}}]}
    if assistant:
        msg["assistant"] = {"name": assistant}
    r = client.post("/api/vapi/tools", json={"message": msg})
    assert r.status_code == 200
    return json.loads(r.json()["results"][0]["result"])


def test_percentage_is_exact():
    assert E.percentage(420, 500)["percentage"] == 84.0
    assert E.percentage(287, 500)["percentage"] == 57.4
    assert not E.percentage(600, 500)["ok"]


def test_every_course_has_source_and_verification_date():
    from app.knowledge.catalog import COURSES
    assert len(COURSES) >= 80
    for c in COURSES:
        assert c["source"] and c["verified_on"]
        if c["eligibility"]["published"]:
            assert c["eligibility"]["source"] and c["eligibility"]["official_text"]
        if c["fee_total"]:
            assert c["fee_source"].startswith("https://adamasuniversity.ac.in/")


def test_inr_formatting():
    assert F.inr(891800) == "Rs 8,91,800"
    assert F.inr(1200) == "Rs 1,200"


def test_eligibility_statuses():
    p = {"qualification": "class12", "marks_12": 72, "subjects": ["physics", "chemistry", "mathematics"], "stream": "science"}
    assert E.check("btech-cse", p)["status"] == "potentially_eligible"  # 45% subject condition pending
    assert E.check("btech-cse", {**p, "subject_marks": {"physics": 70, "mathematics": 75, "chemistry": 68}})["status"] == "eligible"
    assert E.check("btech-cse", {**p, "marks_12": 58})["status"] == "not_eligible"
    assert E.check("bsc-geoinfo", p)["status"] == "verification_required"
    assert E.check("bba", {"qualification": "class12"})["status"] == "more_information_required"


def test_scholarship_math_uses_first_semester_fee():
    r = F.scholarships_for({"marks_12": 90}, "bba")
    assert r["best"]["percent"] == 25
    assert r["best"]["amount"] == round(94311 * 0.25)
    assert F.scholarships_for({"marks_ug": 85}, "mpharm-cology")["options"] == []


def test_unjustified_transfer_is_refused():
    s = new_session()
    out = T.run(s, "transfer_to_core_admissions_agent", {"reason_code": "explicit_request", "unresolved_issue": "wants a human"})
    assert out["transferred"] is False and s.current_agent == "primary"
    out = T.run(s, "transfer_to_core_admissions_agent", {"reason_code": "fees", "unresolved_issue": "fees too high"})
    assert out["transferred"] is False


def test_escalation_engine_blocks_non_reasons():
    s = new_session()
    for reason in ("fees", "eligibility", "competitor", "student_confused", "placement"):
        assert T.run(s, "evaluate_escalation", {"reason": reason})["should_escalate"] is False


def test_voice_flow_with_handoff_context():
    cid = "call-voice-1"
    r = vapi_call(cid, "update_student_profile", {"name": "Arjun", "qualification": "class12", "marks_12": 57, "subjects": ["physics", "chemistry", "mathematics"]})
    assert r["profile"]["name"] == "Arjun"
    r = vapi_call(cid, "check_eligibility", {"course": "B.Tech CSE"})
    assert r["status"] == "not_eligible" and r["alternatives"]
    first = vapi_call(cid, "evaluate_escalation", {"issue": "exception_request", "reason": "exceptional_admission_decision"})
    assert first["should_escalate"] is False and first["blocked_by"]  # explain criteria + alternatives first
    assert vapi_call(cid, "evaluate_escalation", {"issue": "exception_request", "reason": "exceptional_admission_decision"})["should_escalate"] is True
    tr = vapi_call(cid, "transfer_to_core_admissions_agent", {"reason_code": "exceptional_admission_decision", "unresolved_issue": "Exception for B.Tech CSE at 57%"})
    assert tr["transferred"] and tr["handoff"]["student_profile"]["marks_12"] == 57
    ctx = vapi_call(cid, "get_handoff_context", {}, assistant="Core Admissions Specialist")
    assert ctx["ok"] and ctx["student_profile"]["name"] == "Arjun" and ctx["transfer_reason_code"] == "exceptional_admission_decision"
    state = client.get(f"/api/sessions/{cid}").json()
    assert state["current_agent"] == "specialist"
    t = client.get("/api/dashboard/transfers").json()
    assert t["total_transfers"] >= 1 and any(e["reason_code"] == "exceptional_admission_decision" for e in t["events"])


def test_voice_events_record_transcript_and_end():
    cid = "call-voice-2"
    client.post("/api/vapi/events", json={"message": {"type": "transcript", "transcriptType": "final", "role": "user", "transcript": "I got 81% in PCB", "call": {"id": cid}}})
    client.post("/api/vapi/events", json={"message": {"type": "end-of-call-report", "call": {"id": cid}, "analysis": {"summary": "Asked about B.Pharm"}}})
    st = client.get(f"/api/sessions/{cid}").json()
    assert st["profile"]["marks_12"] == 81.0 and st["status"] == "completed"


def test_text_api_and_dashboard():
    s = client.post("/api/sessions", json={"channel": "text"}).json()
    assert "llm_available" not in s
    r = client.post(
        f"/api/sessions/{s['session_id']}/messages",
        json={"text": "What is the fee for MBA?", "mode": "llm"},
    ).json()
    assert "8,11,800" in r["replies"][0]["text"] and r["current_agent"] == "primary"
    assert not any("Gemini" in step for step in r["decision_path"])
    public_config = client.get("/api/public/config").json()
    assert "llm_text_mode" not in public_config
    assert client.post(f"/api/sessions/{s['session_id']}/end").json()["outcome"] == "resolved_by_primary"
    o = client.get("/api/dashboard/overview").json()
    assert o["conversations"] >= 1 and "transfer_rate" in o
    d = client.get(f"/api/dashboard/conversations/{s['session_id']}").json()
    assert d["tool_logs"] and d["summaries"]


def test_specialist_never_loops():
    from app.engine.counsellor import handle_message
    s = new_session()
    handle_message(s, "I want to talk to a human")
    handle_message(s, "No, I really want the specialist please")
    assert s.current_agent == "specialist"
    r = handle_message(s, "I want to talk to a human")
    assert r["current_agent"] == "specialist" and r["replies"][0]["agent"] == "specialist"


def test_knowledge_endpoints():
    assert len(client.get("/api/knowledge/courses").json()) >= 80
    k = client.get("/api/knowledge/items").json()
    assert k["status_counts"]["verified"] > 10 and k["scholarship_policy"]["source_url"].endswith(".pdf")
