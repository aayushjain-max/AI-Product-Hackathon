import os
from fastapi.testclient import TestClient
from app.main import app
from app.seed import seed_database_if_needed

seed_database_if_needed()
client = TestClient(app)


def test_nexus_crm_full_intelligence_suite():
    print("\n" + "=" * 75)
    print(" NEXUS CRM — COMPREHENSIVE INTELLIGENCE & AUTOMATION VERIFICATION ")
    print("=" * 75)

    # 1. Health Check
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["platform"] == "Nexus CRM"
    assert data["scheduler"] == "active"
    print("[PASS] 1. Platform Health & Brand Identity Verified.")

    # 2. Authentication
    login_res = client.post("/api/auth/login", data={"username": "alex.mercer@apexcloud.io", "password": "admin123"})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("[PASS] 2. JWT Authentication & Bearer Header Acquired.")

    # 3. LLM Default Analysis & Explicit Fallback Tracking
    score_res = client.post("/api/ai/lead-score", json={"prospect_id": 1}, headers=headers)
    assert score_res.status_code == 200
    s_data = score_res.json()
    assert "analysis_mode" in s_data
    assert s_data["analysis_mode"] in ["llm", "heuristic"]
    assert "confidence" in s_data
    assert s_data["score"] > 0
    print(f"[PASS] 3. Lead Score & Analysis Source Verified: {s_data['score']}/100 | Mode: '{s_data['analysis_mode']}' (Model: {s_data.get('model')}).")

    call_res = client.post("/api/ai/analyze-call", json={
        "transcript": "Hi David, we are evaluating Nexus CRM for 80 seats. Budget is $45k. Our main pain points are manual logging and lack of pipeline visibility. Competitor Salesforce is too complex for our workflow."
    }, headers=headers)
    assert call_res.status_code == 200
    c_data = call_res.json()
    assert "analysis_mode" in c_data
    assert len(c_data["customer_pain_points"]) > 0
    print(f"[PASS] 4. Call Intelligence Extracted with Mode '{c_data['analysis_mode']}': {len(c_data['customer_pain_points'])} pain points.")

    # 4. Event-Driven "Why is this Stale?" Engine
    from app.database import SessionLocal
    from app.models.prospect import Prospect, PipelineStage
    from datetime import datetime, timedelta
    _db = SessionLocal()
    p2 = _db.query(Prospect).filter(Prospect.id == 2).first()
    if not p2:
        p2 = Prospect(
            id=2,
            organization_id=1,
            owner_id=1,
            first_name="Sarah",
            last_name="Connor",
            email="sarah.connor@cyberdyne.com",
            company="Cyberdyne Systems",
            stage=PipelineStage.PROPOSAL,
            deal_value=50000,
            score=70,
            is_stale=True,
            last_contacted_at=datetime.utcnow() - timedelta(days=6)
        )
        _db.add(p2)
        _db.commit()
    else:
        p2.stage = PipelineStage.PROPOSAL
        p2.is_stale = True
        p2.last_contacted_at = datetime.utcnow() - timedelta(days=6)
        _db.commit()
    _db.close()

    stale_res = client.get("/api/ai/stale-reason/2", headers=headers)
    assert stale_res.status_code == 200
    stale_data = stale_res.json()
    assert stale_data["is_stale"] is True
    assert stale_data["reason_code"] == "PROPOSAL_NO_RESPONSE"
    assert "evidence" in stale_data and len(stale_data["evidence"]) > 0
    assert "analysis_mode" in stale_data
    print(f"[PASS] 5. 'Why is this Stale?' Engine: Code '{stale_data['reason_code']}' | Severity: {stale_data['severity']}.")
    print(f"       • Reason: {stale_data['reason']}")
    print(f"       • Action: {stale_data['recommended_action']}")

    # 5. Auto-Draft Generation in Next Best Action
    next_res = client.post("/api/ai/next-action", json={"prospect_id": 2}, headers=headers)
    assert next_res.status_code == 200
    n_data = next_res.json()
    assert n_data["draft_subject"] is not None
    assert n_data["draft_body"] is not None
    assert n_data["recommendation_id"] is not None
    rec_id = n_data["recommendation_id"]
    print(f"[PASS] 6. Next Best Action & Personalized Email Draft Generated (Rec ID: {rec_id}):")
    print(f"       • Subject: {n_data['draft_subject']}")
    print(f"       • Draft Body Snippet: {n_data['draft_body'][:80]}...")

    # 6. Provider Draft Creation (Queue/Live API)
    draft_res = client.post("/api/ai/create-draft", json={
        "prospect_id": 2,
        "provider": "gmail",
        "recipient_email": "dsterling@nexuslogistics.co",
        "subject": n_data["draft_subject"],
        "body": n_data["draft_body"],
        "recommendation_id": rec_id
    }, headers=headers)
    assert draft_res.status_code == 200
    d_data = draft_res.json()
    assert d_data["status"] == "draft_created"
    assert "Draft created" in d_data["message"] or "Draft prepared" in d_data["message"]
    safe_msg = d_data['message'].replace('✓', '[OK]')
    print(f"[PASS] 7. Draft Creation API Verified: {safe_msg}")

    # 7. Adaptive Feedback Loop
    fb_res = client.post("/api/ai/feedback", json={
        "recommendation_id": rec_id,
        "prospect_id": 2,
        "status": "accepted",
        "draft_created": True,
        "draft_provider": "gmail",
        "draft_edited": True,
        "char_count_original": 200,
        "char_count_final": 140,
        "feedback_notes": "Shortened opening paragraph."
    }, headers=headers)
    assert fb_res.status_code == 200
    print("[PASS] 8. Recommendation Feedback & Editing Metrics Recorded.")

    pref_res = client.get("/api/ai/rep-preferences", headers=headers)
    assert pref_res.status_code == 200
    pref_data = pref_res.json()
    assert "accepted_rate" in pref_data
    assert "preferred_tone" in pref_data
    print(f"[PASS] 9. Rep Adaptive Preference Profile: Accepted Rate {pref_data['accepted_rate']*100:.0f}% · Preferred Tone: '{pref_data['preferred_tone']}'.")

    # 8. Email Threads & OAuth Ingestion
    from app.models.email_sync import EmailAccount, EmailThread, EmailProviderType, MessageDirection
    _db = SessionLocal()
    t_count = _db.query(EmailThread).filter(EmailThread.organization_id == 1).count()
    if t_count == 0:
        acc = _db.query(EmailAccount).filter(EmailAccount.organization_id == 1).first()
        if not acc:
            acc = EmailAccount(
                organization_id=1,
                user_id=1,
                provider=EmailProviderType.GMAIL,
                email_address="alex.mercer@apexcloud.io",
                sync_status="connected"
            )
            _db.add(acc)
            _db.commit()
            _db.refresh(acc)

        t = EmailThread(
            organization_id=1,
            account_id=acc.id,
            prospect_id=1,
            provider=EmailProviderType.GMAIL,
            external_thread_id="test_th_1",
            subject="Proposal Review & Discussion",
            snippet="Let's review the proposal next week.",
            last_message_at=datetime.utcnow(),
            last_message_direction=MessageDirection.INBOUND,
            unanswered=False
        )
        _db.add(t)
        _db.commit()
    _db.close()

    threads_res = client.get("/api/email/threads", headers=headers)
    assert threads_res.status_code == 200
    threads = threads_res.json()
    assert len(threads) > 0
    print(f"[PASS] 10. Email Thread Normalization: {len(threads)} synchronized threads retrieved.")

    oauth_res = client.get("/api/email/oauth/gmail/connect", headers=headers)
    assert oauth_res.status_code == 200
    print(f"[PASS] 11. OAuth Connect Endpoint Verified for Gmail (Configured: {oauth_res.json()['configured']}).")

    # 9. Daily Digest (Slack / Teams)
    digest_settings = client.get("/api/digest/settings", headers=headers)
    assert digest_settings.status_code == 200
    digests = digest_settings.json()
    assert len(digests) >= 2
    print(f"[PASS] 12. Daily Digest Settings: {len(digests)} active webhook channels configured (Slack & Teams).")

    # 10. Manager & Multi-Tenant Dashboard
    mgr_res = client.get("/api/manager/dashboard", headers=headers)
    assert mgr_res.status_code == 200
    mgr_data = mgr_res.json()
    assert "overview" in mgr_data
    assert "rep_performance" in mgr_data
    assert "stale_reasons_breakdown" in mgr_data
    assert "drill_down" in mgr_data
    print(f"[PASS] 13. Manager Team Dashboard KPIs Verified:")
    print(f"       • Total Prospects: {mgr_data['overview']['total_prospects']} · Stale Leads: {mgr_data['overview']['stale_leads']}")
    print(f"       • Rep Performance Compliance Tracking: {len(mgr_data['rep_performance'])} reps monitored")
    print(f"       • Stale Reasons Breakdown: {mgr_data['stale_reasons_breakdown']}")

    # 11. Scheduled Maintenance Automation
    maint_res = client.post("/api/tasks/run-daily-maintenance", headers=headers)
    assert maint_res.status_code == 200
    m_run = maint_res.json()
    assert m_run["status"] == "success"
    print(f"[PASS] 14. Scheduled CRM Maintenance: {m_run['total_prospects_updated']} accounts processed in {m_run['duration_ms']}ms.")

    print("\n" + "=" * 75)
    print(" ALL BACKEND INTELLIGENCE & AUTOMATION REQUIREMENTS VERIFIED! ")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    test_nexus_crm_full_intelligence_suite()
