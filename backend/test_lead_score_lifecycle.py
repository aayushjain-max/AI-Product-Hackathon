"""
Comprehensive Lead Score Lifecycle & Regression Test Suite
Tests all factors, recalculation triggers, persistence, and API responses.
"""
import sys
import os
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal
from app.models.prospect import Prospect
from app.models.activity import Activity
from app.models.call import Call
from app.models.user import User
from app.services.auth_service import create_access_token
from app.ai.priority import calculate_lead_score_heuristics, recalculate_prospect_score

client = TestClient(app)

def run_tests():
    print("=" * 80)
    print(" LEAD SCORE LIFECYCLE & RECALCULATION VERIFICATION SUITE")
    print("=" * 80)

    # 1. Login & Token
    db = SessionLocal()
    u = db.query(User).first()
    token = create_access_token({"sub": u.email, "role": u.role.value, "org_id": u.organization_id})
    headers = {"Authorization": f"Bearer {token}"}
    print("[PASS] 1. Authentication successful with JWT.")

    # 2. Create a clean test prospect
    unique_suffix = int(datetime.utcnow().timestamp())
    test_email = f"lead_{unique_suffix}@scoretest.io"
    
    create_payload = {
        "first_name": "TestLead",
        "last_name": f"Enterprise_{unique_suffix}",
        "email": test_email,
        "company": f"ScoreTest Corp {unique_suffix}",
        "deal_value": 50000.0,
        "stage": "lead",
        "title": "VP of Revenue",
        "notes": "Evaluation test lead"
    }

    create_res = client.post("/api/prospects", json=create_payload, headers=headers)
    assert create_res.status_code == 201, f"Failed to create prospect: {create_res.text}"
    p_data = create_res.json()
    prospect_id = p_data["id"]
    initial_score = p_data["score"]
    initial_priority = p_data["priority"]

    print(f"[PASS] 2. Prospect created. Initial Score: {initial_score}/100 | Priority: {initial_priority}")
    assert initial_score == 54, f"Expected initial score 54, got {initial_score}"
    assert initial_priority == "medium", f"Expected medium priority, got {initial_priority}"

    # 3. Add an Activity (Outreach email) -> Recalculates score with 1 activity + recency
    act_res = client.post(
        f"/api/prospects/{prospect_id}/activities",
        json={
            "prospect_id": prospect_id,
            "type": "email",
            "title": "Initial Outreach Email",
            "description": "Sent enterprise architecture brief",
            "status": "completed"
        },
        headers=headers
    )
    assert act_res.status_code == 201, f"Failed to create activity: {act_res.text}"
    
    p_after_act = client.get(f"/api/prospects/{prospect_id}", headers=headers).json()
    print(f"[PASS] 3. Activity created. Updated Score: {p_after_act['score']}/100 | Priority: {p_after_act['priority']}")
    assert p_after_act["score"] == 63, f"Expected score 63, got {p_after_act['score']}"
    assert p_after_act["priority"] == "medium", f"Expected medium, got {p_after_act['priority']}"

    # 4. Add a Note -> Recalculates score (2 activities: email + note activity)
    note_res = client.post(
        f"/api/prospects/{prospect_id}/notes",
        json={
            "prospect_id": prospect_id,
            "title": "Meeting Prep Note",
            "content": "Stakeholder confirmed budget authority."
        },
        headers=headers
    )
    assert note_res.status_code == 201, f"Failed to create note: {note_res.text}"
    
    p_after_note = client.get(f"/api/prospects/{prospect_id}", headers=headers).json()
    print(f"[PASS] 4. Note added. Updated Score: {p_after_note['score']}/100")
    assert p_after_note["score"] == 66, f"Expected score 66, got {p_after_note['score']}"

    # 5. Log a Call -> Recalculates score with 1 call (+5), new activity (+3), and AI stage recommendation
    call_res = client.post(
        "/api/calls",
        json={
            "prospect_id": prospect_id,
            "title": "Discovery Call with Stakeholder",
            "duration_seconds": 900,
            "transcript": "Sarah: Great to speak with you. We are ready to proceed."
        },
        headers=headers
    )
    assert call_res.status_code == 201, f"Failed to log call: {call_res.text}"
    
    p_after_call = client.get(f"/api/prospects/{prospect_id}", headers=headers).json()
    print(f"[PASS] 5. Call logged with transcript AI analysis. Updated Score: {p_after_call['score']}/100 | Stage: {p_after_call['stage']}")
    assert p_after_call["score"] == 79, f"Expected score 79, got {p_after_call['score']}"

    # 6. Test Deal Value sensitivity on a new lead
    deal_lead_res = client.post(
        "/api/prospects",
        json={
            "first_name": "Deal",
            "last_name": f"Sizing_{unique_suffix}",
            "email": f"dealsizing_{unique_suffix}@scoretest.io",
            "company": "Deal Sizing Corp",
            "deal_value": 2000.0,
            "stage": "lead"
        },
        headers=headers
    )
    assert deal_lead_res.status_code == 201
    deal_lead = deal_lead_res.json()
    assert deal_lead["score"] == 41, f"Expected 41, got {deal_lead['score']}"
    print(f"[PASS] 6a. Entry-level deal value ($2k) initial score: {deal_lead['score']}/100")

    # Update deal value to $100k (+20 pts instead of +2 pts -> +18 pts difference)
    patch_deal_res = client.patch(
        f"/api/prospects/{deal_lead['id']}",
        json={"deal_value": 100000.0},
        headers=headers
    )
    assert patch_deal_res.status_code == 200
    deal_lead_up = patch_deal_res.json()
    assert deal_lead_up["score"] == 59, f"Expected 59, got {deal_lead_up['score']}"
    print(f"[PASS] 6b. Updated deal value ($100k) recalculated score: {deal_lead_up['score']}/100 (+18 pts)")

    # 7. Verify unrelated changes do NOT change the score
    unrelated_res = client.patch(
        f"/api/prospects/{deal_lead['id']}",
        json={"phone": "+1 555 999 8888", "title": "Chief Information Officer"},
        headers=headers
    )
    assert unrelated_res.status_code == 200
    deal_lead_unrelated = unrelated_res.json()
    assert deal_lead_unrelated["score"] == 59, "Score changed unexpectedly on unrelated update"
    print(f"[PASS] 7. Unrelated field edit (phone, title) preserved exact score ({deal_lead_unrelated['score']}/100).")

    # 8. Test Activity Deletion -> Score recalculates downwards
    act1 = client.post(
        f"/api/prospects/{deal_lead['id']}/activities",
        json={"prospect_id": deal_lead["id"], "type": "task", "title": "Temp Task", "status": "completed"},
        headers=headers
    ).json()
    score_with_act = client.get(f"/api/prospects/{deal_lead['id']}", headers=headers).json()["score"]
    assert score_with_act == 62, f"Expected 62, got {score_with_act}"

    # Now delete the activity
    del_res = client.delete(f"/api/activities/{act1['id']}", headers=headers)
    assert del_res.status_code == 204
    score_after_del = client.get(f"/api/prospects/{deal_lead['id']}", headers=headers).json()["score"]
    assert score_after_del == 59, f"Expected score to revert to 59 after deleting activity, got {score_after_del}"
    print(f"[PASS] 8. Deleting activity recalculated score back down: {score_with_act} -> {score_after_del}.")

    # 9. Test explicit recalculate-score endpoint
    recalc_res = client.post(f"/api/prospects/{deal_lead['id']}/recalculate-score", headers=headers)
    assert recalc_res.status_code == 200
    assert recalc_res.json()["score"] == 59
    print(f"[PASS] 9. Explicit /recalculate-score endpoint returned consistent score: {recalc_res.json()['score']}/100.")

    # 10. Test Pipeline Metrics average score accuracy
    metrics_res = client.get("/api/prospects/metrics", headers=headers)
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_prospects"] > 0
    assert metrics["average_score"] > 0
    print(f"[PASS] 10. Pipeline Metrics average lead score: {metrics['average_score']}/100 across {metrics['total_prospects']} prospects.")

    # 11. Test Email Send recalculation
    email_send_res = client.post(
        "/api/email/send",
        json={
            "prospect_id": deal_lead["id"],
            "subject": "Follow up on proposal",
            "body": "Hi there, following up on our proposal discussion.",
            "recipient_email": deal_lead["email"]
        },
        headers=headers
    )
    assert email_send_res.status_code == 200
    score_after_email = client.get(f"/api/prospects/{deal_lead['id']}", headers=headers).json()["score"]
    # 59 + 3 (email activity) + 6 (recency bonus) = 68
    assert score_after_email == 68, f"Expected 68, got {score_after_email}"
    print(f"[PASS] 11. Sending email recalculated score: 59 -> {score_after_email}/100.")

    # 12. Test Calendar Meeting Schedule recalculation
    cal_res = client.post(
        "/api/calendar/schedule",
        json={
            "prospect_id": deal_lead["id"],
            "title": "Executive Product Demo",
            "start_time": (datetime.utcnow() + timedelta(days=2)).isoformat(),
            "duration_minutes": 45
        },
        headers=headers
    )
    assert cal_res.status_code == 201
    score_after_meeting = client.get(f"/api/prospects/{deal_lead['id']}", headers=headers).json()["score"]
    # 68 + 3 (meeting activity) = 71
    assert score_after_meeting == 71, f"Expected 71, got {score_after_meeting}"
    print(f"[PASS] 12. Scheduling calendar meeting recalculated score: 68 -> {score_after_meeting}/100.")

    # 13. Test Pipeline Stage Progression directly on deal_lead
    patch_stage_res = client.patch(
        f"/api/prospects/{deal_lead['id']}",
        json={"stage": "proposal"},
        headers=headers
    )
    assert patch_stage_res.status_code == 200
    deal_lead_proposal = patch_stage_res.json()
    # Stage change from lead (+5) to proposal (+30) adds +25 pts, plus pipeline change activity (+3 pts)
    # Total: 20 + 30 + 20 + 8 + 6 + 6 (recency) + 9 (3 activities) = 99
    assert deal_lead_proposal["score"] == 99
    print(f"[PASS] 13. Moving stage from 'lead' to 'proposal' recalculated score to: {deal_lead_proposal['score']}/100.")

    print("\n" + "=" * 80)
    print(" ALL 13 LEAD SCORE LIFECYCLE & RECALCULATION TESTS PASSED PERFECTLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()
