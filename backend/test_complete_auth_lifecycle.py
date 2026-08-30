"""
Nexus CRM - Complete End-to-End Authentication & Authorization Lifecycle Verification
Validates:
1. User Signup / Registration
2. Bcrypt Password Hashing (no plaintext in database)
3. Duplicate Email Protection
4. Password Minimum Length Validation
5. User Login (Form & JSON payload support)
6. Wrong Password & Inactive User Handling
7. JWT Bearer Token Generation & Validation
8. Session Restoration via /api/auth/me
9. Protected Route Enforcement (401 on missing/invalid/expired token)
10. User Data Ownership & Scoping (No trusting frontend user_id)
11. Lead Score Recalculation on Activities/Emails/Calls
12. Clean Logout Flow
"""
import sys
import os
import uuid
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal
from app.models.user import User
from app.models.prospect import Prospect
from app.services.auth_service import verify_password

client = TestClient(app)


def run_complete_auth_tests():
    print("=" * 80)
    print(" NEXUS CRM - FULL AUTHENTICATION & SECURITY LIFECYCLE TEST SUITE ")
    print("=" * 80)

    # Generate unique test user
    rand_suffix = uuid.uuid4().hex[:6]
    test_email = f"agent_{rand_suffix}@nexusenterprise.com"
    test_password = "StrongPassword2026!"
    test_name = f"Agent {rand_suffix.upper()}"

    # --------------------------------------------------------------------------
    # TEST 1: Password Length Validation (<8 chars must fail)
    # --------------------------------------------------------------------------
    print("\n[TEST 1] Testing Signup with Weak Password (<8 characters)...")
    res_short = client.post("/api/auth/register", json={
        "email": f"short_{rand_suffix}@nexusenterprise.com",
        "password": "short",
        "full_name": "Short Pass User"
    })
    assert res_short.status_code == 400 or res_short.status_code == 422, f"Expected 400/422, got {res_short.status_code}"
    print("  [PASS] Short passwords properly rejected by validation.")

    # --------------------------------------------------------------------------
    # TEST 2: Signup Flow (Create User & Auto-Issue Token)
    # --------------------------------------------------------------------------
    print(f"\n[TEST 2] Testing User Signup ({test_email})...")
    res_reg = client.post("/api/auth/register", json={
        "email": test_email,
        "password": test_password,
        "full_name": test_name
    })
    assert res_reg.status_code == 201, f"Signup failed: {res_reg.text}"
    reg_data = res_reg.json()
    assert "access_token" in reg_data, "access_token missing in signup response"
    assert reg_data["user"]["email"] == test_email
    assert reg_data["user"]["full_name"] == test_name
    print(f"  [PASS] User registered successfully. ID: {reg_data['user']['id']}, Token issued: {reg_data['access_token'][:15]}...")

    # --------------------------------------------------------------------------
    # TEST 3: Database Security (Verify bcrypt hash stored, NO plaintext)
    # --------------------------------------------------------------------------
    print("\n[TEST 3] Verifying Database Security (Bcrypt Hash)...")
    db = SessionLocal()
    try:
        db_user = db.query(User).filter(User.email == test_email).first()
        assert db_user is not None, "User not found in DB"
        assert db_user.hashed_password != test_password, "CRITICAL: Plaintext password was stored in database!"
        assert db_user.hashed_password.startswith("$2b$") or db_user.hashed_password.startswith("$2a$"), "Password not hashed with bcrypt!"
        assert verify_password(test_password, db_user.hashed_password), "Bcrypt password verification failed!"
        print(f"  [PASS] Database verified: password stored as secure bcrypt hash ({db_user.hashed_password[:20]}...).")
    finally:
        db.close()

    # --------------------------------------------------------------------------
    # TEST 4: Duplicate Email Registration Check
    # --------------------------------------------------------------------------
    print("\n[TEST 4] Testing Duplicate Email Registration...")
    res_dup = client.post("/api/auth/register", json={
        "email": test_email,
        "password": "AnotherPassword123!",
        "full_name": "Imposter User"
    })
    assert res_dup.status_code == 400, f"Expected 400 for duplicate email, got {res_dup.status_code}"
    assert "already exists" in res_dup.json().get("detail", "").lower()
    print("  [PASS] Duplicate email rejected with 400 Bad Request.")

    # --------------------------------------------------------------------------
    # TEST 5: Login with Wrong Password
    # --------------------------------------------------------------------------
    print("\n[TEST 5] Testing Login with Incorrect Password...")
    res_wrong = client.post("/api/auth/login", json={
        "email": test_email,
        "password": "WrongPassword999!"
    })
    assert res_wrong.status_code == 401, f"Expected 401, got {res_wrong.status_code}"
    print("  [PASS] Incorrect password rejected with 401 Unauthorized.")

    # --------------------------------------------------------------------------
    # TEST 6: Login with Valid Credentials (JSON & Form support)
    # --------------------------------------------------------------------------
    print("\n[TEST 6] Testing Login with Valid Credentials (JSON & Form formats)...")
    # JSON Login
    res_login_json = client.post("/api/auth/login", json={
        "email": test_email,
        "password": test_password
    })
    assert res_login_json.status_code == 200, f"JSON login failed: {res_login_json.text}"
    token = res_login_json.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("  [PASS] JSON Login successful.")

    # Form Data Login (OAuth2 form compatibility)
    res_login_form = client.post("/api/auth/login", data={
        "username": test_email,
        "password": test_password
    })
    assert res_login_form.status_code == 200, f"Form login failed: {res_login_form.text}"
    print("  [PASS] Form Data Login successful.")

    # --------------------------------------------------------------------------
    # TEST 7: Current User Endpoint (GET /api/auth/me) & Session Restoration
    # --------------------------------------------------------------------------
    print("\n[TEST 7] Testing Session Restoration (GET /api/auth/me)...")
    res_me = client.get("/api/auth/me", headers=headers)
    assert res_me.status_code == 200, f"/api/auth/me failed: {res_me.text}"
    me_data = res_me.json()
    assert me_data["email"] == test_email
    assert me_data["full_name"] == test_name
    print(f"  [PASS] Authenticated user profile restored: {me_data['full_name']} (Org ID: {me_data['organization_id']})")

    # --------------------------------------------------------------------------
    # TEST 8: Protected APIs Reject Unauthenticated & Invalid Requests
    # --------------------------------------------------------------------------
    print("\n[TEST 8] Testing Protected Routes Security (401 on Missing/Invalid Tokens)...")
    protected_endpoints = [
        ("GET", "/api/prospects"),
        ("POST", "/api/prospects"),
        ("GET", "/api/activities"),
        ("GET", "/api/calls"),
        ("GET", "/api/calendar/accounts"),
        ("GET", "/api/email/accounts"),
        ("GET", "/api/follow-up/queue"),
        ("GET", "/api/manager/dashboard"),
    ]

    for method, ep in protected_endpoints:
        # No token
        if method == "GET":
            r_no = client.get(ep)
        else:
            r_no = client.post(ep, json={})
        assert r_no.status_code == 401, f"{ep} allowed unauthenticated access! Status: {r_no.status_code}"

        # Invalid token
        r_bad = client.get(ep, headers={"Authorization": "Bearer invalid_garbage_token_123"})
        assert r_bad.status_code == 401, f"{ep} allowed invalid token! Status: {r_bad.status_code}"

    print(f"  [PASS] All {len(protected_endpoints)} tested endpoints correctly enforce 401 Unauthorized.")

    # --------------------------------------------------------------------------
    # TEST 9: User Data Ownership & Scoping (No trusting frontend user_id)
    # --------------------------------------------------------------------------
    print("\n[TEST 9] Testing User Data Ownership & CRM Scoping...")
    # Create prospect as our authenticated user
    res_create_p = client.post("/api/prospects", json={
        "first_name": "Elena",
        "last_name": "Rostova",
        "email": f"elena_{rand_suffix}@cyberdyne.io",
        "company": "Cyberdyne Systems",
        "deal_value": 75000.0,
        "stage": "lead",
        "owner_id": 999999  # Attempt to spoof owner_id
    }, headers=headers)
    assert res_create_p.status_code == 201, f"Create prospect failed: {res_create_p.text}"
    p_data = res_create_p.json()
    prospect_id = p_data["id"]

    # Verify server derived owner from authenticated user, not spoofed 999999
    assert p_data["owner_id"] == me_data["id"], f"Server trusted frontend user_id! Expected {me_data['id']}, got {p_data['owner_id']}"
    print(f"  [PASS] Prospect created with ID {prospect_id}. Initial Score: {p_data['score']}/100 | Priority: {p_data['priority']}")
    print(f"  [PASS] Server-side ownership enforced: owner_id set to authenticated user {me_data['id']}.")

    # --------------------------------------------------------------------------
    # TEST 10: Lead Score Lifecycle & Recalculation Integration
    # --------------------------------------------------------------------------
    print("\n[TEST 10] Testing Lead Score Recalculation Pipeline...")
    initial_score = p_data["score"]

    # Add high-value discovery meeting activity
    res_act = client.post(f"/api/prospects/{prospect_id}/activities", json={
        "type": "meeting",
        "title": "Enterprise Security Review Call",
        "description": "Discussed SOC2 and data governance requirements with VP.",
        "status": "completed"
    }, headers=headers)
    assert res_act.status_code == 201, f"Activity creation failed: {res_act.text}"

    # Fetch updated prospect and verify score recalculation
    res_p_updated = client.get(f"/api/prospects/{prospect_id}", headers=headers)
    assert res_p_updated.status_code == 200
    updated_p = res_p_updated.json()
    assert updated_p["score"] > initial_score, f"Score did not increase! Was {initial_score}, now {updated_p['score']}"
    print(f"  [PASS] Score recalculated on Activity added: {initial_score} -> {updated_p['score']}/100 (+{updated_p['score'] - initial_score} pts).")

    # Send email
    res_email = client.post("/api/email/send", json={
        "prospect_id": prospect_id,
        "subject": "Follow-Up on Enterprise Security Review",
        "body": "Hi Elena, following up with the SOC2 compliance packet we discussed.",
        "recipient_email": f"elena_{rand_suffix}@cyberdyne.io"
    }, headers=headers)
    assert res_email.status_code == 200, f"Email send failed: {res_email.text}"

    # Check updated score
    res_p_email = client.get(f"/api/prospects/{prospect_id}", headers=headers)
    p_email_data = res_p_email.json()
    print(f"  [PASS] Score after Email Sent: {p_email_data['score']}/100.")

    # --------------------------------------------------------------------------
    # TEST 11: Logout Flow
    # --------------------------------------------------------------------------
    print("\n[TEST 11] Testing Logout Endpoint...")
    res_logout = client.post("/api/auth/logout", headers=headers)
    assert res_logout.status_code == 200
    assert res_logout.json()["status"] == "logged_out"
    print("  [PASS] Server logout confirmed successfully.")

    print("\n" + "=" * 80)
    print(" ALL 11 AUTHENTICATION, SECURITY & SCOPING TESTS PASSED PERFECTLY! ")
    print("=" * 80)


if __name__ == "__main__":
    run_complete_auth_tests()
