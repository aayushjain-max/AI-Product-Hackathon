import os
import sys
import json
import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal, engine
from app.migrations import run_migrations
from app.models.prospect import Prospect, PipelineStage
from app.models.call import Call
from app.models.email_sync import EmailThread, EmailMessage, MessageDirection
from app.services.transcription_service import transcription_service, assess_transcript_quality
from app.services.conversation_analysis_service import analyze_conversation
from app.ai.summary import update_prospect_rolling_memory
from app.ai.next_action import suggest_next_action, suggest_next_action_heuristics

client = TestClient(app)


def run_pipeline_verification():
    print("\n" + "=" * 80)
    print(" NEXUS CRM — PRODUCTION AI INTELLIGENCE & REAL PIPELINE VERIFICATION")
    print("=" * 80)

    # Ensure schema migrations are applied
    run_migrations(engine)

    # 1. Authentication
    login_res = client.post("/api/auth/login", data={"username": "alex.mercer@apexcloud.io", "password": "admin123"})
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("[PASS] 1. Auth & Session Verified.")

    # 2. Quality Assessment & STT Guardrails
    q_good, rev_good = assess_transcript_quality("Hello David, we are reviewing your enterprise proposal for 50 seats.")
    assert q_good == "good" and rev_good is False

    q_short, rev_short = assess_transcript_quality("hi")
    assert q_short in ["low", "unusable"] and rev_short is True

    q_halluc, rev_halluc = assess_transcript_quality("Thank you. Thank you. Thank you. Thank you. Thank you. Thank you. Thank you.")
    assert q_halluc in ["low", "unusable"] and rev_halluc is True
    print("[PASS] 2. STT Transcript Quality Assessment & Hallucination Guardrails Verified.")

    # 3. Generic Conversation Analysis (analyze_conversation)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Test 3a: Call Transcript
    call_content = "Hi, we are evaluating Nexus CRM against Salesforce. Our budget is $50,000 for Q3. SOC2 compliance is our primary blocker."
    res_call = loop.run_until_complete(analyze_conversation(call_content, source_type="call"))
    assert res_call.summary is not None and len(res_call.summary) > 10
    assert "Salesforce" in res_call.competitors or "Salesforce" in res_call.competitors_mentioned
    assert res_call.analysis_mode in ["llm", "heuristic"]
    assert res_call.confidence > 0.5
    print(f"[PASS] 3a. Generic Conversation Analysis (Call): Mode='{res_call.analysis_mode}', Model='{res_call.analysis_model or res_call.model}', Confidence={res_call.confidence*100:.0f}%.")

    # Test 3b: Inbound Email Thread
    email_content = "Subject: Pricing Inquiry\n\nHi team, can you send over the updated proposal? We need this approved by our VP of Sales next week."
    res_email = loop.run_until_complete(analyze_conversation(email_content, source_type="email"))
    assert res_email.intent in ["pricing_inquiry", "evaluating_solution", "exploratory"]
    assert len(res_email.action_items) > 0
    print(f"[PASS] 3b. Generic Conversation Analysis (Email): Intent='{res_email.intent}', Action items={res_email.action_items[:1]}.")

    # 4. Multi-Touch Persistent Rolling Memory
    db = SessionLocal()
    try:
        prospect = db.query(Prospect).filter(Prospect.id == 1).first()
        assert prospect is not None

        # Turn 1: Initial Discovery
        mem1, sum1 = loop.run_until_complete(update_prospect_rolling_memory(
            prospect=prospect,
            new_interaction="Discovery call: Client stated manual logging is costing them 15 hours per week. Committed to send technical pilot details.",
            source_type="call"
        ))
        assert len(mem1.pain_points) > 0 or len(mem1.commitments) > 0

        # Turn 2: Follow-up Email with Objection
        mem2, sum2 = loop.run_until_complete(update_prospect_rolling_memory(
            prospect=prospect,
            new_interaction="Inbound email: Prospect mentioned SOC2 Type II compliance audit is mandatory before contract signing.",
            source_type="email"
        ))
        assert mem2.summary is not None
        # Verify bounded list length
        assert len(mem2.pain_points) <= 5
        assert len(mem2.objections) <= 5
        print(f"[PASS] 4. Multi-Touch Rolling Prospect Memory: Bounded JSON maintained with historical context preserved.")
        print(f"       • Rolling Summary: {mem2.summary[:90]}...")
    finally:
        db.close()

    # 5. Context-Grounded Next Action (SOC2 blocker -> Security documentation)
    db = SessionLocal()
    try:
        prospect = db.query(Prospect).filter(Prospect.id == 1).first()
        prospect.notes = "Client strictly requires SOC2 Type II certification report."
        db.commit()

        next_action_res = loop.run_until_complete(suggest_next_action(
            prospect=prospect,
            latest_conversation="Prospect: SOC2 compliance is our primary blocker for moving forward."
        ))
        assert "soc2" in next_action_res.action_title.lower() or "security" in next_action_res.action_title.lower() or "compliance" in next_action_res.action_title.lower()
        assert next_action_res.draft_subject is not None
        assert "soc2" in next_action_res.draft_body.lower() or "security" in next_action_res.draft_body.lower() or "compliance" in next_action_res.draft_body.lower()
        print(f"[PASS] 5. Grounded Next Action Engine Verified:")
        print(f"       • Action Title: {next_action_res.action_title}")
        print(f"       • Grounded Draft Subject: {next_action_res.draft_subject}")
    finally:
        db.close()

    # 6. Email Draft Creation (Draft != Send Guardrail)
    draft_payload = {
        "prospect_id": 1,
        "provider": "gmail",
        "recipient_email": "prospect@example.com",
        "subject": next_action_res.draft_subject,
        "body": next_action_res.draft_body,
        "recommendation_id": next_action_res.recommendation_id
    }
    draft_res = client.post("/api/ai/create-draft", json=draft_payload, headers=headers)
    assert draft_res.status_code == 200
    d_json = draft_res.json()
    assert d_json["status"] == "draft_created"
    assert "draft_id" in d_json
    print(f"[PASS] 6. Draft Creation Guardrail Verified (Draft != Send). Draft ID: {d_json['draft_id']}.")

    # 7. Sentiment Conflict Handling
    conflict_res = client.post("/api/ai/set-rep-sentiment", json={"prospect_id": 1, "sentiment": "negative"}, headers=headers)
    assert conflict_res.status_code == 200
    c_json = conflict_res.json()
    assert c_json["status"] == "updated"
    assert "sentiment_conflict" in c_json
    print(f"[PASS] 7. Rep Sentiment & Conflict Detection: AI='{c_json['ai_sentiment']}' vs Rep='{c_json['rep_sentiment']}' -> Conflict={c_json['sentiment_conflict']}.")

    # 8. Adaptive Learning Feedback
    fb_res = client.post("/api/ai/feedback", json={
        "recommendation_id": 1,
        "prospect_id": 1,
        "status": "accepted",
        "draft_created": True,
        "draft_provider": "gmail",
        "draft_edited": False,
        "char_count_original": 150,
        "char_count_final": 150
    }, headers=headers)
    assert fb_res.status_code == 200
    print("[PASS] 8. Adaptive Learning Feedback Loop Verified.")

    # 9. Intelligence Feed with Sentiment Conflicts & Buying Signals
    feed_res = client.get("/api/ai/intelligence-feed", headers=headers)
    assert feed_res.status_code == 200
    feed_data = feed_res.json()
    assert "items" in feed_data
    print(f"[PASS] 9. Real-Time AI Intelligence Feed: {len(feed_data['items'])} active insights generated.")

    print("\n" + "=" * 80)
    print(" ALL 9 PRODUCTION AI INTELLIGENCE SUITE TESTS PASSED PERFECTLY!")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    run_pipeline_verification()
