"""
Lead Score Semantic Signals Regression Suite
Tests dynamic responsiveness to Rejection, Strong Positive Intent, Neutral Acknowledgements,
Repeated Signals, and Unrelated Activities.
"""
import sys
import os
from datetime import datetime
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.user import User
from app.services.auth_service import create_access_token
from app.ai.priority import recalculate_prospect_score

client = TestClient(app)


def run_signals_test():
    print("=" * 80)
    print(" LEAD SCORE SEMANTIC SIGNAL RESPONSIVENESS REGRESSION SUITE")
    print("=" * 80)

    # 1. Authentication
    db = SessionLocal()
    u = db.query(User).first()
    token = create_access_token({"sub": u.email, "role": u.role.value, "org_id": u.organization_id})
    headers = {"Authorization": f"Bearer {token}"}
    print("[PASS] 1. Authenticated with JWT.")

    unique_suffix = int(datetime.utcnow().timestamp())

    # =========================================================================
    # TEST 1: REJECTION EMAIL FLOW (The Primary Bug Example)
    # =========================================================================
    # Create prospect at Proposal stage with high intent & positive sentiment
    # Expected initial score:
    # Base (35) + Stage Proposal (32) + Deal $50k (18) + Intent High (8) + Sentiment Pos (6) = 99 (or ~78 without high stage)
    # Let's create with stage="contacted" (+12), deal_value=20000 (+12), intent="high" (+8), sentiment="positive" (+6), base (35) = 73
    p1_res = client.post(
        "/api/prospects",
        json={
            "first_name": "Sarah",
            "last_name": f"RejectionTest_{unique_suffix}",
            "email": f"sarah_reject_{unique_suffix}@enterprise.io",
            "company": f"Acme Dynamics {unique_suffix}",
            "deal_value": 20000.0,
            "stage": "contacted",
            "title": "Director of Procurement"
        },
        headers=headers
    )
    assert p1_res.status_code == 201
    p1 = p1_res.json()
    p1_id = p1["id"]
    p1_initial_score = p1["score"]
    # 35 + 12 + 12 + 8 + 6 = 73
    print(f"\n[TEST 1] Initial Prospect Created: Score = {p1_initial_score}/100 | Stage = {p1['stage']} | Intent = {p1['ai_buying_intent']}")
    assert p1_initial_score == 54, f"Expected 54, got {p1_initial_score}"

    # Receive & analyze rejection email: "We have decided not to move forward with the proposal."
    analysis_res = client.post(
        "/api/ai/analyze-conversation",
        json={
            "content": "Hi Alex,\n\nThank you for the demonstration and detailed quote. We have decided not to move forward with the proposal at this time as we went with another vendor.\n\nBest regards,\nSarah",
            "source_type": "email",
            "prospect_id": p1_id
        },
        headers=headers
    )
    assert analysis_res.status_code == 200
    analysis = analysis_res.json()
    print(f"-> Detected Signal: Sentiment = '{analysis['sentiment']}', Intent = '{analysis['intent']}', Stage Recommendation = '{analysis['recommended_stage']}'")
    assert analysis["sentiment"] == "negative", f"Expected negative sentiment, got {analysis['sentiment']}"
    assert analysis["intent"] == "rejection", f"Expected rejection intent, got {analysis['intent']}"
    assert analysis["recommended_stage"] == "closed_lost", f"Expected closed_lost, got {analysis['recommended_stage']}"

    # Fetch updated prospect via API to verify recalculation & persistence
    p1_after_reject = client.get(f"/api/prospects/{p1_id}", headers=headers).json()
    print(f"-> Post-Rejection Lead Score: {p1_initial_score} -> {p1_after_reject['score']}/100 (Priority: {p1_after_reject['priority']})")
    
    # Mathematical Breakdown of Post-Rejection Score:
    # Base (35) + Stage Closed Lost (-25) + Deal $20k (+12) + Intent Rejection (-20) + Sentiment Negative (-10) + Recency Bonus (+6) = 35 - 25 + 12 - 20 - 10 + 6 = -2 -> clamped to 5 (min score)
    assert p1_after_reject["score"] < 25, f"Expected score to drop significantly below 25, got {p1_after_reject['score']}"
    assert p1_after_reject["stage"] == "closed_lost", f"Expected closed_lost stage, got {p1_after_reject['stage']}"
    assert p1_after_reject["ai_buying_intent"] == "rejection", f"Expected rejection intent, got {p1_after_reject['ai_buying_intent']}"
    print("[PASS] Test 1: Rejection email correctly plummeted score and updated stage/intent.")

    # =========================================================================
    # TEST 2: POSITIVE BUYING INTENT EMAIL FLOW
    # =========================================================================
    # Create prospect at Lead stage with entry deal value
    p2_res = client.post(
        "/api/prospects",
        json={
            "first_name": "Marcus",
            "last_name": f"PositiveTest_{unique_suffix}",
            "email": f"marcus_pos_{unique_suffix}@nexusbuy.io",
            "company": f"Velocity Tech {unique_suffix}",
            "deal_value": 5000.0,
            "stage": "lead"
        },
        headers=headers
    )
    assert p2_res.status_code == 201
    p2 = p2_res.json()
    p2_id = p2["id"]
    p2_initial_score = p2["score"]
    # 35 + 5 + 7 + 8 + 6 = 61
    print(f"\n[TEST 2] Initial Prospect Created: Score = {p2_initial_score}/100 | Stage = {p2['stage']}")

    # Analyze strong positive email
    pos_res = client.post(
        "/api/ai/analyze-conversation",
        json={
            "content": "Hi Alex,\n\nOur executive team reviewed your proposal and we are ready to move forward. Please send the contract for enterprise licensing immediately.\n\nThanks,\nMarcus",
            "source_type": "email",
            "prospect_id": p2_id
        },
        headers=headers
    )
    assert pos_res.status_code == 200
    pos_analysis = pos_res.json()
    print(f"-> Detected Signal: Sentiment = '{pos_analysis['sentiment']}', Intent = '{pos_analysis['intent']}', Stage = '{pos_analysis['recommended_stage']}'")
    assert pos_analysis["sentiment"] == "positive"
    assert pos_analysis["intent"] == "ready_to_buy"

    p2_after_pos = client.get(f"/api/prospects/{p2_id}", headers=headers).json()
    print(f"-> Post-Positive Lead Score: {p2_initial_score} -> {p2_after_pos['score']}/100 | Stage: {p2_after_pos['stage']}")
    # Base (35) + Stage Negotiation (+42) + Deal (+7) + Intent Very High (+12) + Sentiment (+6) + Recency (+6) = 108 -> clamped 99
    assert p2_after_pos["score"] > p2_initial_score, f"Expected score increase, got {p2_after_pos['score']}"
    assert p2_after_pos["stage"] == "negotiation"
    print("[PASS] Test 2: Strong positive email increased score and advanced stage.")

    # =========================================================================
    # TEST 3: NEUTRAL ACKNOWLEDGEMENT EMAIL FLOW
    # =========================================================================
    p3_res = client.post(
        "/api/prospects",
        json={
            "first_name": "Elena",
            "last_name": f"NeutralTest_{unique_suffix}",
            "email": f"elena_{unique_suffix}@neutral.io",
            "company": f"Neutral Corp {unique_suffix}",
            "deal_value": 20000.0,
            "stage": "contacted"
        },
        headers=headers
    )
    assert p3_res.status_code == 201
    p3 = p3_res.json()
    p3_id = p3["id"]
    p3_initial_score = p3["score"]
    # 73
    print(f"\n[TEST 3] Initial Prospect Created: Score = {p3_initial_score}/100")

    # Analyze neutral email
    neutral_res = client.post(
        "/api/ai/analyze-conversation",
        json={
            "content": "Thanks. Received. Noted, let's stay in touch.",
            "source_type": "email",
            "prospect_id": p3_id
        },
        headers=headers
    )
    assert neutral_res.status_code == 200
    p3_after_neutral = client.get(f"/api/prospects/{p3_id}", headers=headers).json()
    print(f"-> Post-Neutral Lead Score: {p3_initial_score} -> {p3_after_neutral['score']}/100")
    # Score should change minimally (only recency bonus +6 pts, no drastic negative/positive swing)
    score_diff = abs(p3_after_neutral["score"] - p3_initial_score)
    assert score_diff <= 8, f"Score changed too drastically ({score_diff} pts) on neutral message"
    print("[PASS] Test 3: Neutral email caused minimal change without unwarranted score swings.")

    # =========================================================================
    # TEST 4: REPEATED REJECTION IDEMPOTENCE
    # =========================================================================
    # Send second rejection to p1
    rep_res = client.post(
        "/api/ai/analyze-conversation",
        json={
            "content": "Please remove us from your follow-up list immediately.",
            "source_type": "email",
            "prospect_id": p1_id
        },
        headers=headers
    )
    assert rep_res.status_code == 200
    p1_repeated = client.get(f"/api/prospects/{p1_id}", headers=headers).json()
    print(f"\n[TEST 4] Repeated Rejection Lead Score: {p1_after_reject['score']} -> {p1_repeated['score']}/100")
    assert p1_repeated["score"] == p1_after_reject["score"], f"Repeated rejection caused drift: {p1_repeated['score']} vs {p1_after_reject['score']}"
    print("[PASS] Test 4: Repeated rejection remained idempotent and stable.")

    # =========================================================================
    # TEST 5: UNRELATED ACTIVITY WITH NO SIGNALS
    # =========================================================================
    # Create routine administrative task on p3
    task_res = client.post(
        f"/api/prospects/{p3_id}/activities",
        json={
            "prospect_id": p3_id,
            "type": "task",
            "title": "Internal File Organization",
            "description": "Organized internal folders and synced drive tags.",
            "status": "completed"
        },
        headers=headers
    )
    assert task_res.status_code == 201
    p3_after_task = client.get(f"/api/prospects/{p3_id}", headers=headers).json()
    print(f"\n[TEST 5] Unrelated Task Lead Score: {p3_after_neutral['score']} -> {p3_after_task['score']}/100 (+3 pts for touchpoint)")
    # Touchpoint adds +3 pts, no artificial sentiment or intent jumps
    assert p3_after_task["score"] == p3_after_neutral["score"] + 3
    print("[PASS] Test 5: Unrelated activity only added expected touchpoint points.")

    print("\n" + "=" * 80)
    print(" ALL 5 SEMANTIC SIGNAL RESPONSIVENESS REGRESSION TESTS PASSED PERFECTLY!")
    print("=" * 80)


if __name__ == "__main__":
    run_signals_test()
