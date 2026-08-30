"""
Backend API Comprehensive Verification Test Script
Tests all core CRM endpoints without needing pytest.
"""
import sys
import os
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app

client = TestClient(app)


def test_api():
    print("1. Testing Health Endpoint...")
    res = client.get("/health")
    assert res.status_code == 200, f"Health failed: {res.text}"
    assert res.json()["status"] == "healthy"
    print("   [PASS] Health check is healthy.")

    print("\n2. Testing Authentication (Login)...")
    res = client.post(
        "/api/auth/login",
        data={"username": "sarah.chen@apexcloud.io", "password": "admin123"}
    )
    assert res.status_code == 200, f"Login failed: {res.text}"
    token_data = res.json()
    token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"   [PASS] Login successful. Access token acquired: {token[:15]}...")

    print("\n3. Testing Auth /me Endpoint...")
    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200
    user_me = res.json()
    assert user_me["email"] == "sarah.chen@apexcloud.io"
    print(f"   [PASS] User profile retrieved: {user_me['full_name']} ({user_me['role']})")

    print("\n4. Testing Pipeline Metrics...")
    res = client.get("/api/prospects/metrics", headers=headers)
    assert res.status_code == 200
    metrics = res.json()
    assert metrics["total_prospects"] > 0
    print(f"   [PASS] Total prospects: {metrics['total_prospects']}, Total value: ${metrics['total_deal_value']:,.2f}")

    print("\n5. Testing Prospects Listing...")
    res = client.get("/api/prospects", headers=headers)
    assert res.status_code == 200
    prospects_data = res.json()
    assert len(prospects_data["items"]) > 0
    first_prospect = prospects_data["items"][0]
    print(f"   [PASS] Found {prospects_data['total']} prospects. Top prospect: {first_prospect['company']} ({first_prospect['stage']})")

    print("\n6. Testing AI Call Analysis Endpoint...")
    sample_transcript = """
    Sarah: Hi Robert, great to speak. How are you evaluating CRM tools for your 50 reps?
    Robert: We are definitely interested, our current software is too slow. But our budget is capped at $40k for this year.
    Sarah: We can easily fit within $40k with our growth tier. Can I send over a customized proposal for your team?
    Robert: Yes please, send that over by Friday and let us schedule a demo next Tuesday.
    """
    res = client.post(
        "/api/ai/analyze-call",
        json={"transcript": sample_transcript},
        headers=headers
    )
    assert res.status_code == 200
    ai_call_res = res.json()
    print(f"   [PASS] Sentiment: {ai_call_res['sentiment']} ({ai_call_res['sentiment_score']})")
    print(f"          Summary: {ai_call_res['summary']}")
    print(f"          Action items: {ai_call_res['action_items']}")

    print("\n7. Testing AI Lead Scoring Endpoint...")
    res = client.post(
        "/api/ai/lead-score",
        json={"prospect_id": first_prospect["id"]},
        headers=headers
    )
    assert res.status_code == 200
    score_res = res.json()
    print(f"   [PASS] Lead Score: {score_res['score']}/100, Priority: {score_res['priority']}")
    print(f"          Rationale: {score_res['rationale']}")

    print("\n8. Testing AI Next Action Endpoint...")
    res = client.post(
        "/api/ai/next-action",
        json={"prospect_id": first_prospect["id"]},
        headers=headers
    )
    assert res.status_code == 200
    next_action_res = res.json()
    print(f"   [PASS] Suggested Action: {next_action_res['action_title']} (Channel: {next_action_res['recommended_channel']})")

    print("\n9. Testing Calendar & Email Routes...")
    res = client.get("/api/calendar/events", headers=headers)
    assert res.status_code == 200
    events = res.json()
    print(f"   [PASS] Upcoming Calendar Events: {len(events)}")

    res = client.get(f"/api/email/templates?prospect_id={first_prospect['id']}", headers=headers)
    assert res.status_code == 200
    templates = res.json()
    print(f"   [PASS] Available Email Templates: {len(templates)}")

    print("\n10. Testing AI Generate Email from Prompt Endpoint...")
    res = client.post(
        "/api/ai/generate-email",
        json={
            "prospect_id": first_prospect["id"],
            "prompt": "i want to ask him what his requirement and expectations are",
            "tone": "professional"
        },
        headers=headers
    )
    assert res.status_code == 200, f"Generate email failed: {res.text}"
    gen_email_res = res.json()
    assert "subject" in gen_email_res and "body" in gen_email_res
    print(f"   [PASS] Generated Email Subject: {gen_email_res['subject']}")
    print(f"          Body snippet: {gen_email_res['body'][:80]}...")

    print("\n=======================================================")
    print(" ALL BACKEND API ENDPOINTS VERIFIED SUCCESSFULLY! ")
    print("=======================================================")


if __name__ == "__main__":
    test_api()
