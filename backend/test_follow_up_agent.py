import os
import sys
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus

client = TestClient(app)


def test_follow_up_agent_suite():
    print("\n" + "=" * 75)
    print(" NEXUS AI FOLLOW-UP AGENT — COMPREHENSIVE VERIFICATION SUITE ")
    print("=" * 75)

    # 1. Health Check
    res = client.get("/health")
    assert res.status_code == 200
    print("[PASS] 1. Platform Health Check Verified.")

    # 2. Authentication
    login_res = client.post("/api/auth/login", data={"username": "alex.mercer@apexcloud.io", "password": "admin123"})
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("[PASS] 2. JWT Authentication Verified.")

    # 3. Prioritized Follow-Up Queue Endpoint
    queue_res = client.get("/api/follow-up/queue", headers=headers)
    assert queue_res.status_code == 200, f"Queue failed: {queue_res.text}"
    queue_data = queue_res.json()
    assert "items" in queue_data
    assert "critical_count" in queue_data
    assert "total" in queue_data
    print(f"[PASS] 3. Follow-Up Queue API Verified: {queue_data['total']} items (Critical: {queue_data['critical_count']}, High: {queue_data['high_count']}).")
    if queue_data["items"]:
        top_item = queue_data["items"][0]
        print(f"       Top Item: {top_item['company']} | Urgency: {top_item['follow_up_urgency_score']}/100 ({top_item['priority']}) | Why Now: {top_item['why_now']}")

    # 4. Commitments Listing Endpoint
    commits_res = client.get("/api/follow-up/commitments", headers=headers)
    assert commits_res.status_code == 200
    commits_data = commits_res.json()
    print(f"[PASS] 4. Commitments API Verified: {len(commits_data)} commitments tracked.")
    for c in commits_data[:3]:
        print(f"       Commitment: '{c['action']}' | Owner: {c['owner']} | Status: {c['status']} | Evidence: {c['evidence'][:60]}...")

    # 5. Single Prospect Follow-Up Recommendation Endpoint
    rec_res = client.get("/api/follow-up/prospect/1", headers=headers)
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert "follow_up_urgency_score" in rec_data
    assert "why_now" in rec_data
    assert "next_best_action" in rec_data
    assert "evidence" in rec_data
    print(f"[PASS] 5. Prospect Recommendation Verified: '{rec_data['next_best_action']}' (Channel: {rec_data['channel']}, Timing: {rec_data['suggested_timing']}).")

    # 6. Recommendation Feedback Endpoint (👍 / 👎 with reason tag)
    rec_id = rec_data.get("recommendation_id") or 1
    fb_res = client.post(
        f"/api/follow-up/recommendations/{rec_id}/feedback",
        json={
            "recommendation_id": rec_id,
            "prospect_id": 1,
            "feedback_rating": "helpful",
            "feedback_reason": "wrong_timing",
            "feedback_notes": "Timely reminder on enterprise pricing",
            "final_action": rec_data["next_best_action"],
            "draft_edited": False,
            "char_count_original": 120,
            "char_count_final": 120
        },
        headers=headers
    )
    assert fb_res.status_code == 200
    fb_data = fb_res.json()
    assert fb_data["status"] == "feedback_recorded"
    print(f"[PASS] 6. Recommendation Feedback Verified (Rating: {fb_data['rating']}).")

    # 7. Snooze & Dismiss Endpoints
    snooze_res = client.post(
        f"/api/follow-up/recommendations/{rec_id}/snooze",
        json={"days": 1},
        headers=headers
    )
    assert snooze_res.status_code == 200
    print(f"[PASS] 7. Snooze Action Verified.")

    # 8. End-to-End Hackathon Demo Scenario
    print("\n--- HACKATHON DEMO SCENARIO VERIFICATION ---")
    db = SessionLocal()
    try:
        # Step A: Create or locate Acme Corp
        acme = db.query(Prospect).filter(Prospect.company == "Acme Corp").first()
        if not acme:
            acme = Prospect(
                organization_id=1,
                first_name="Sarah",
                last_name="Jenkins",
                email="sarah.jenkins@acmecorp.com",
                company="Acme Corp",
                title="VP of Procurement",
                deal_value=95000.0,
                stage=PipelineStage.QUALIFIED,
                score=88,
                priority=PriorityLevel.CRITICAL,
                notes="Strategic Enterprise evaluation for 120 seats."
            )
            db.add(acme)
            db.commit()
            db.refresh(acme)

        # Step B: AI analyzes call transcript with explicit promises
        demo_transcript = (
            "Sarah Jenkins: Hi Alex, we reviewed the initial demo with our team. "
            "Please send us enterprise pricing and the SOC2 documentation tomorrow so our security team can review. "
            "Alex Mercer: Absolutely Sarah, I'll send those tomorrow morning along with our implementation roadmap."
        )

        call_analyze_res = client.post(
            "/api/ai/analyze-call",
            json={
                "transcript": demo_transcript,
                "prospect_id": acme.id
            },
            headers=headers
        )
        assert call_analyze_res.status_code == 200
        call_ai_data = call_analyze_res.json()
        print(f"[PASS] A. Call Transcript Analyzed for Acme Corp: {len(call_ai_data.get('structured_commitments', []))} commitments detected.")

        # Step C: Verify commitments were created in database
        acme_commits = db.query(Commitment).filter(Commitment.prospect_id == acme.id).all()
        assert len(acme_commits) >= 2, f"Expected at least 2 commitments, found {len(acme_commits)}"
        print(f"[PASS] B. Two Commitments Extracted into Database:")
        for c in acme_commits:
            owner_val = c.owner.value if hasattr(c.owner, 'value') else c.owner
            print(f"       - '{c.action}' (Due: {c.due_date}, Owner: {owner_val}, Evidence: {c.evidence})")

        # Step D: Simulate time passing (commitments become overdue)
        now = datetime.utcnow()
        for c in acme_commits:
            c.due_date = now - timedelta(days=2)
            c.status = CommitmentStatus.OVERDUE
        db.commit()

        # Step E: FollowUpAgent detects overdue commitments & surfaces Critical Follow-Up
        acme_follow_up = client.get(f"/api/follow-up/prospect/{acme.id}", headers=headers).json()
        assert acme_follow_up["priority"] == "critical"
        assert acme_follow_up["follow_up_urgency_score"] >= 80
        assert "pricing" in acme_follow_up["draft_subject"].lower() or "soc2" in acme_follow_up["draft_subject"].lower() or "acme" in acme_follow_up["draft_subject"].lower()
        print(f"[PASS] C. FollowUpAgent Surfaced CRITICAL Follow-Up:")
        print(f"       Urgency Score: {acme_follow_up['follow_up_urgency_score']}/100")
        print(f"       Why Now: {acme_follow_up['why_now']}")
        print(f"       Recommended Action: {acme_follow_up['next_best_action']}")
        print(f"       Generated Draft Subject: {acme_follow_up['draft_subject']}")
        print(f"       Grounded Evidence Count: {len(acme_follow_up['evidence'])}")

        # Step F: Rep completes commitment
        first_commit = acme_commits[0]
        complete_res = client.post(f"/api/follow-up/commitments/{first_commit.id}/complete", headers=headers)
        assert complete_res.status_code == 200
        print(f"[PASS] D. Rep Completed Commitment '{first_commit.action}'.")

        print("\n" + "=" * 75)
        print(" ALL FOLLOW-UP AGENT TESTS & DEMO FLOW PASSED SUCCESSFULLY! ")
        print("=" * 75 + "\n")

    finally:
        db.close()


if __name__ == "__main__":
    test_follow_up_agent_suite()
