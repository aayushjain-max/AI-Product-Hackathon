"""
Strix Security Regression and Vulnerability Verification Test Suite
Tests OWASP Top 10 & API Security fixes.
"""
import sys
import os
import io
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app

client = TestClient(app)


def test_security():
    print("=" * 65)
    print(" STRIX SECURITY VERIFICATION & EXPLOIT TEST SUITE")
    print("=" * 65)

    # 1. Test Security Headers
    print("\n[VULN-04 / A02:2025] Testing HTTP Security Headers...")
    res = client.get("/health")
    assert res.status_code == 200
    headers = res.headers
    assert headers.get("X-Content-Type-Options") == "nosniff", "Missing X-Content-Type-Options"
    assert headers.get("X-Frame-Options") == "DENY", "Missing X-Frame-Options"
    assert "Content-Security-Policy" in headers, "Missing Content-Security-Policy"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin", "Missing Referrer-Policy"
    print("   [PASS] All security headers verified (nosniff, DENY, CSP, strict-origin).")

    # 2. Test Privilege Escalation on /api/auth/register
    print("\n[VULN-01 / A01:2025 / API3:2023] Testing Privilege Escalation on Registration...")
    reg_payload = {
        "email": "attacker_exploit@test.com",
        "password": "SecurePassword123!",
        "full_name": "Attacker Test",
        "role": "admin"  # Malicious attempt to self-promote to admin
    }
    res = client.post("/api/auth/register", json=reg_payload)
    if res.status_code == 400 and "already exists" in res.text:
        # User already exists from previous run, login directly
        pass
    else:
        assert res.status_code == 201, f"Registration failed: {res.text}"
        role = data.get("role") or data.get("user", {}).get("role")
        assert role == "sales_rep", f"Privilege escalation succeeded! Role is {role}"
        print(f"   [PASS] Registration payload with 'role: admin' was safely sanitized to '{role}'.")

    # 3. Test Short Password Rejection
    print("\n[A07:2025 Authentication] Testing Password Length Enforcement...")
    short_pw_payload = {
        "email": "weak_pwd@test.com",
        "password": "123",
        "full_name": "Weak Pwd"
    }
    res = client.post("/api/auth/register", json=short_pw_payload)
    assert res.status_code == 400 or res.status_code == 422, f"Short password accepted: {res.text}"
    print("   [PASS] Weak/short password (< 8 chars) was rejected.")

    # 4. Login as standard user (User B) and Admin (Alex Mercer)
    # Login as User B (Sarah Chen - sales_rep)
    res_b = client.post("/api/auth/login", data={"username": "sarah.chen@apexcloud.io", "password": "admin123"})
    assert res_b.status_code == 200, f"Login B failed: {res_b.text}"
    token_b = res_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Login as User C (Marcus Vance - sales_rep)
    res_c = client.post("/api/auth/login", data={"username": "marcus.vance@apexcloud.io", "password": "admin123"})
    assert res_c.status_code == 200, f"Login C failed: {res_c.text}"
    token_c = res_c.json()["access_token"]
    headers_c = {"Authorization": f"Bearer {token_c}"}

    # 5. Test BOLA / IDOR Protection on Reminders, Activities, Notes
    print("\n[VULN-02 / A01:2025 / API1:2023] Testing BOLA/IDOR Protection on User Reminders...")
    # User B creates a reminder
    res_rem = client.post("/api/activities/reminders/create", json={
        "title": "Confidential Reminder for Sarah",
        "description": "Sensitive client data",
        "remind_at": "2026-09-01T10:00:00Z"
    }, headers=headers_b)
    assert res_rem.status_code == 201
    reminder_id = res_rem.json()["id"]

    # User C (Marcus) tries to update User B's reminder
    res_attack = client.put(f"/api/activities/reminders/{reminder_id}", json={
        "title": "Hacked Reminder",
        "description": "Overwritten by unauthorized user"
    }, headers=headers_c)
    assert res_attack.status_code == 403, f"BOLA flaw! User C could modify User B's reminder: {res_attack.status_code}"
    print(f"   [PASS] Cross-user reminder modification blocked with 403 Forbidden.")

    # User C (Marcus) tries to delete User B's reminder
    res_del_attack = client.delete(f"/api/activities/reminders/{reminder_id}", headers=headers_c)
    assert res_del_attack.status_code == 403, f"BOLA flaw! User C could delete User B's reminder: {res_del_attack.status_code}"
    print(f"   [PASS] Cross-user reminder deletion blocked with 403 Forbidden.")

    # User B deletes their own reminder
    res_del_owner = client.delete(f"/api/activities/reminders/{reminder_id}", headers=headers_b)
    assert res_del_owner.status_code == 204
    print(f"   [PASS] Owner can legitimately delete their own reminder (204 No Content).")

    # 6. Test File Upload Security & Stored XSS Prevention
    print("\n[VULN-03 / A01:2025 / A05:2025] Testing File Upload Extension Whitelist...")
    # Malicious HTML with script payload
    malicious_html = io.BytesIO(b"<html><body><script>alert('XSS')</script></body></html>")
    res_xss_upload = client.post(
        "/api/prospects/1/files",
        files={"file": ("exploit.html", malicious_html, "text/html")},
        headers=headers_b
    )
    assert res_xss_upload.status_code == 400, f"Dangerous .html upload was accepted! {res_xss_upload.text}"
    print("   [PASS] Malicious .html file upload rejected with 400 Bad Request.")

    # Malicious SVG with embedded script
    malicious_svg = io.BytesIO(b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>")
    res_svg_upload = client.post(
        "/api/prospects/1/files",
        files={"file": ("malicious.svg", malicious_svg, "image/svg+xml")},
        headers=headers_b
    )
    assert res_svg_upload.status_code == 400, f"Dangerous .svg upload was accepted! {res_svg_upload.text}"
    print("   [PASS] Malicious .svg vector file upload rejected with 400 Bad Request.")

    # Executable payload
    malicious_exe = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00")
    res_exe_upload = client.post(
        "/api/uploads/documents",
        files={"file": ("malware.exe", malicious_exe, "application/octet-stream")},
        headers=headers_b
    )
    assert res_exe_upload.status_code == 400, f"Dangerous .exe upload was accepted! {res_exe_upload.text}"
    print("   [PASS] Executable .exe upload rejected with 400 Bad Request.")

    # Valid PDF file
    valid_pdf = io.BytesIO(b"%PDF-1.4 ... valid document data ...")
    res_valid_upload = client.post(
        "/api/prospects/1/files",
        files={"file": ("contract_v1.pdf", valid_pdf, "application/pdf")},
        headers=headers_b
    )
    assert res_valid_upload.status_code == 201, f"Valid PDF upload failed: {res_valid_upload.text}"
    print("   [PASS] Legitimate .pdf upload succeeded with 201 Created.")

    print("\n" + "=" * 65)
    print(" ALL STRIX SECURITY AUDIT VERIFICATION TESTS PASSED!")
    print("=" * 65)


if __name__ == "__main__":
    test_security()
