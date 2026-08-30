import os
import sys
import json
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.models.recommendation import Recommendation

client = TestClient(app)


def test_e2e_full_follow_up_lifecycle():
    """
    Validates the end-to-end scenario specified in requirement 8 & 5:
    1. Call: "I'll send pricing and SOC2 tomorrow."
       -> Two commitments created (Pricing + SOC2)
    2. Tomorrow passes -> Commitments become overdue
    3. Follow-Up Agent creates critical recommendation -> Appears in queue
    4. User snoozes until tomorrow -> Recommendation disappears from queue
    5. Refresh -> Recommendation remains snoozed
    6. Snooze expires -> Recommendation returns to queue with recalculated urgency
    7. User completes recommendation referencing pricing commitment -> Only pricing completed; SOC2 remains pending/overdue
    8. Prospect sends new email -> AI analyzes email -> Commitments & next action re-evaluated
    9. Regression test for selective commitment completion semantics
    """
    db = SessionLocal()
    try:
        # Step 1: Authentication
        login_res = client.post("/api/auth/login", data={"username": "alex.mercer@apexcloud.io", "password": "admin123"})
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Step 2: Create a clean test prospect
        test_company = f"E2E Test Corp {int(datetime.utcnow().timestamp())}"
        prospect = Prospect(
            organization_id=1,
            first_name="Marcus",
            last_name="Vance",
            email=f"marcus.vance.{int(datetime.utcnow().timestamp())}@e2etest.io",
            company=test_company,
            title="Chief Information Security Officer",
            deal_value=120000.0,
            stage=PipelineStage.QUALIFIED,
            score=75,
            priority=PriorityLevel.HIGH,
            notes="Enterprise evaluation for 250 seats."
        )
        db.add(prospect)
        db.commit()
        db.refresh(prospect)
        prospect_id = prospect.id

        # Clean existing commitments for safety
        db.query(Commitment).filter(Commitment.prospect_id == prospect_id).delete()
        db.query(Recommendation).filter(Recommendation.prospect_id == prospect_id).delete()
        db.commit()

        # Step 3: Call with explicit promises: "I'll send pricing and SOC2 tomorrow."
        call_transcript = (
            "Marcus Vance: We need to review the enterprise commercials and security certifications with our board. "
            "Alex Mercer: Absolutely Marcus, I'll send pricing and SOC2 tomorrow."
        )

        call_res = client.post(
            "/api/ai/analyze-call",
            json={
                "transcript": call_transcript,
                "prospect_id": prospect_id
            },
            headers=headers
        )
        assert call_res.status_code == 200

        # Step 4: Verify exactly 2 commitments created
        commitments = db.query(Commitment).filter(Commitment.prospect_id == prospect_id).all()
        assert len(commitments) == 2, f"Expected 2 commitments, found {len(commitments)}"
        
        pricing_commit = next((c for c in commitments if "pricing" in c.action.lower()), None)
        soc2_commit = next((c for c in commitments if "soc2" in c.action.lower() or "security" in c.action.lower()), None)
        assert pricing_commit is not None, "Pricing commitment was not created"
        assert soc2_commit is not None, "SOC2 commitment was not created"

        # Step 5: Tomorrow passes -> simulate time shift making commitments overdue
        now = datetime.utcnow()
        pricing_commit.due_date = now - timedelta(days=1)
        pricing_commit.status = CommitmentStatus.OVERDUE
        soc2_commit.due_date = now - timedelta(days=1)
        soc2_commit.status = CommitmentStatus.OVERDUE
        db.commit()

        # Step 6: Follow-Up Agent creates critical recommendation & appears in queue
        rec_res = client.get(f"/api/follow-up/prospect/{prospect_id}", headers=headers)
        assert rec_res.status_code == 200
        rec_data = rec_res.json()
        rec_id = rec_data["recommendation_id"]
        assert rec_data["priority"] == "critical"
        assert rec_data["follow_up_urgency_score"] >= 80
        assert "pricing" in rec_data["draft_subject"].lower() or "soc2" in rec_data["draft_subject"].lower() or "documentation" in rec_data["draft_subject"].lower()
        # Verify factuality: no "I have attached"
        assert "i have attached" not in rec_data["draft_body"].lower()

        # Check queue contains item
        queue_res = client.get("/api/follow-up/queue", headers=headers)
        assert queue_res.status_code == 200
        queue_items = queue_res.json()["items"]
        matching_in_queue = [item for item in queue_items if item["prospect_id"] == prospect_id]
        assert len(matching_in_queue) == 1, "Expected recommendation to appear in active queue"

        # Step 7: User snoozes until tomorrow
        tomorrow_iso = (now + timedelta(days=1)).isoformat()
        snooze_res = client.post(
            f"/api/follow-up/recommendations/{rec_id}/snooze",
            json={"snooze_until": tomorrow_iso, "preset": "tomorrow"},
            headers=headers
        )
        assert snooze_res.status_code == 200
        snooze_data = snooze_res.json()
        assert snooze_data["status"] == "snoozed"

        # Step 8: Recommendation disappears from active queue
        queue_after_snooze = client.get("/api/follow-up/queue", headers=headers).json()
        assert not any(item["prospect_id"] == prospect_id for item in queue_after_snooze["items"]), "Snoozed recommendation must NOT appear in active queue"
        assert queue_after_snooze["snoozed_count"] >= 1

        # Step 9: Page refresh -> remains snoozed
        queue_refresh = client.get("/api/follow-up/queue", headers=headers).json()
        assert not any(item["prospect_id"] == prospect_id for item in queue_refresh["items"]), "Snoozed recommendation must remain excluded upon queue refresh"

        # Step 10: Snooze expires (time passes past snoozed_until)
        rec_db = db.query(Recommendation).filter(Recommendation.id == rec_id).first()
        rec_db.snoozed_until = now - timedelta(minutes=5)
        db.commit()

        # Step 11: Queue fetch auto-reactivates and returns recommendation with recalculated urgency
        queue_after_expiry = client.get("/api/follow-up/queue", headers=headers).json()
        matching_after_expiry = [item for item in queue_after_expiry["items"] if item["prospect_id"] == prospect_id]
        assert len(matching_after_expiry) == 1, "Expired snooze recommendation must automatically return to active queue"
        assert matching_after_expiry[0]["priority"] == "critical"
        assert matching_after_expiry[0]["follow_up_urgency_score"] >= 80

        # Step 12: Selective Completion Semantics Test
        # Create a separate commitment (e.g. 103) that is NOT part of this recommendation's commitments_json
        separate_commit = Commitment(
            organization_id=1,
            prospect_id=prospect_id,
            user_id=1,
            title="Schedule executive board review",
            action="Schedule executive board review",
            owner="sales_rep",
            source_type="call",
            status="overdue",
            due_date=now - timedelta(days=1),
            confidence=0.92,
            source_timestamp=now,
            evidence="Alex promised to schedule executive board review."
        )
        db.add(separate_commit)
        db.commit()
        db.refresh(separate_commit)
        separate_commit_id = separate_commit.id

        # Update recommendation to specifically reference only pricing_commit.id
        rec_db.commitments_json = json.dumps([pricing_commit.id])
        db.commit()

        # Complete the recommendation
        complete_rec_res = client.post(f"/api/follow-up/recommendations/{rec_id}/complete", headers=headers)
        assert complete_rec_res.status_code == 200
        
        # Verify: pricing_commit is COMPLETED, while soc2_commit and separate_commit remain OVERDUE!
        db.refresh(pricing_commit)
        db.refresh(soc2_commit)
        db.refresh(separate_commit)
        assert pricing_commit.status in [CommitmentStatus.COMPLETED, "completed"]
        assert soc2_commit.status in [CommitmentStatus.OVERDUE, "overdue"]
        assert separate_commit.status in [CommitmentStatus.OVERDUE, "overdue"]

        # Step 13: Prospect sends new inbound email
        inbound_body = (
            "Hi Alex, our security team reviewed the initial overview. "
            "Please send enterprise pricing and SOC2 documentation by Friday so we can finalize the contract."
        )
        inbound_res = client.post(
            "/api/email/inbound",
            json={
                "prospect_id": prospect_id,
                "subject": "Security Team Follow-up & Documentation Request",
                "body": inbound_body,
                "sender_email": prospect.email
            },
            headers=headers
        )
        assert inbound_res.status_code == 200
        inbound_data = inbound_res.json()
        assert inbound_data["status"] == "processed"

        # Step 14: AI Follow-Up Agent re-evaluates next action
        reeval_res = client.get(f"/api/follow-up/prospect/{prospect_id}", headers=headers)
        assert reeval_res.status_code == 200
        reeval_data = reeval_res.json()
        assert reeval_data["priority"] in ["critical", "high"]
        assert "pricing" in reeval_data["next_best_action"].lower() or "soc2" in reeval_data["next_best_action"].lower() or "security" in reeval_data["next_best_action"].lower()
        print("\n[SUCCESS] End-to-End Follow-Up Lifecycle & Completion Semantics Verified Successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    test_e2e_full_follow_up_lifecycle()
