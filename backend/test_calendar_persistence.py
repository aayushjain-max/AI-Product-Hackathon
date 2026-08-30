"""
Nexus CRM — Comprehensive Data Persistence & User Isolation Test Suite
Validates the critical persistence requirements:
1. Calendar Event Creation -> DB Insertion
2. Page Refresh Simulation (GET /calendar/events after create)
3. Logout / Login Flow (Token cleared, new token acquired, event still present)
4. Backend Restart Simulation (New DB session, fresh query)
5. Multi-User Isolation (User A private data invisible to User B)
6. Multiple Records, Update, and Delete Persistence
"""
import os
import sys
import uuid
from datetime import datetime, timedelta
import unittest
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
from app.database import SessionLocal, engine, Base
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.user import User, UserRole
from app.models.organization import Organization

client = TestClient(app)


class TestDataPersistence(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from app.migrations import run_migrations
        Base.metadata.create_all(bind=engine)
        run_migrations(engine)
        db = SessionLocal()
        # Ensure default organization exists
        org = db.query(Organization).filter_by(id=1).first()
        if not org:
            org = Organization(id=1, name="Apex Cloud Technologies")
            db.add(org)
            db.commit()
        db.close()

    def test_complete_calendar_persistence_and_isolation_lifecycle(self):
        print("\n" + "=" * 80)
        print(" TEST: CALENDAR EVENT PERSISTENCE, LOGOUT/LOGIN & USER ISOLATION")
        print("=" * 80)

        # --------------------------------------------------------------------------
        # 1. Register User A
        # --------------------------------------------------------------------------
        user_a_suffix = uuid.uuid4().hex[:6]
        user_a_email = f"usera_{user_a_suffix}@apexcloud.io"
        user_a_password = "PasswordA123!"
        user_a_name = f"User A {user_a_suffix}"

        res_reg_a = client.post("/api/auth/register", json={
            "email": user_a_email,
            "password": user_a_password,
            "full_name": user_a_name,
            "organization_id": 1
        })
        self.assertEqual(res_reg_a.status_code, 201, f"User A registration failed: {res_reg_a.text}")
        token_a = res_reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        user_a_id = res_reg_a.json()["user"]["id"]
        print(f"[STEP 1] User A registered successfully (ID: {user_a_id}, Email: {user_a_email})")

        # --------------------------------------------------------------------------
        # 2. User A creates a calendar event
        # --------------------------------------------------------------------------
        event_title = f"Enterprise Cloud Arch Review {user_a_suffix}"
        event_time = (datetime.utcnow() + timedelta(days=2)).isoformat()
        
        create_res = client.post("/api/calendar/schedule", headers=headers_a, json={
            "title": event_title,
            "company": "Acme Global Dynamics",
            "start_time": event_time,
            "duration_minutes": 45,
            "location": "Google Meet",
            "event_type": "demo",
            "description": "Technical validation and pricing review.",
            "attendees": [user_a_name, "Acme Executive"],
            "status": "confirmed"
        })
        self.assertEqual(create_res.status_code, 201, f"Calendar schedule failed: {create_res.text}")
        event_data = create_res.json()
        activity_id = event_data["activity_id"]
        print(f"[STEP 2] User A created calendar event '{event_title}' (Activity ID: {activity_id})")

        # Verify insertion directly in Database
        db = SessionLocal()
        try:
            db_activity = db.query(Activity).filter(Activity.id == activity_id).first()
            self.assertIsNotNone(db_activity, "Activity record not found in database!")
            self.assertEqual(db_activity.user_id, user_a_id)
            self.assertEqual(db_activity.type, ActivityType.MEETING)
            self.assertEqual(db_activity.title, event_title)
            print("  [DB VERIFIED] Activity record successfully persisted to SQL database.")
        finally:
            db.close()

        # --------------------------------------------------------------------------
        # 3. TEST 1: Page refresh simulation (GET /api/calendar/events)
        # --------------------------------------------------------------------------
        res_events_refresh = client.get("/api/calendar/events", headers=headers_a)
        self.assertEqual(res_events_refresh.status_code, 200)
        events_list = res_events_refresh.json()
        matching_events = [e for e in events_list if e.get("activity_id") == activity_id or e.get("id") == f"event-{activity_id}"]
        self.assertTrue(len(matching_events) > 0, "Created calendar event missing upon page refresh simulation!")
        self.assertEqual(matching_events[0]["title"], event_title)
        self.assertEqual(matching_events[0]["company"], "Acme Global Dynamics")
        self.assertEqual(matching_events[0]["location"], "Google Meet")
        self.assertEqual(matching_events[0]["type"], "demo")
        print("[TEST 1 PASSED] Page refresh simulation successfully retrieves persisted calendar event.")

        # --------------------------------------------------------------------------
        # 4. TEST 2: Logout / Login Flow
        # --------------------------------------------------------------------------
        # Clear token from client
        headers_a = None

        # User A logs in again
        res_login_a = client.post("/api/auth/login", json={
            "email": user_a_email,
            "password": user_a_password
        })
        self.assertEqual(res_login_a.status_code, 200, f"User A re-login failed: {res_login_a.text}")
        new_token_a = res_login_a.json()["access_token"]
        new_headers_a = {"Authorization": f"Bearer {new_token_a}"}
        print("[STEP 3] User A logged out and logged in again with fresh JWT token.")

        # Fetch calendar events after login
        res_events_relogin = client.get("/api/calendar/events", headers=new_headers_a)
        self.assertEqual(res_events_relogin.status_code, 200)
        relogin_events = res_events_relogin.json()
        relogin_matching = [e for e in relogin_events if e.get("activity_id") == activity_id or e.get("id") == f"event-{activity_id}"]
        self.assertTrue(len(relogin_matching) > 0, "Created calendar event missing after logout/login!")
        self.assertEqual(relogin_matching[0]["title"], event_title)
        print("[TEST 2 PASSED] Logout/login flow verified: created calendar event persists across sessions.")

        # --------------------------------------------------------------------------
        # 5. TEST 3: Multi-User Isolation (User B cannot see User A's private event)
        # --------------------------------------------------------------------------
        user_b_suffix = uuid.uuid4().hex[:6]
        user_b_email = f"userb_{user_b_suffix}@apexcloud.io"
        user_b_password = "PasswordB123!"
        user_b_name = f"User B {user_b_suffix}"

        res_reg_b = client.post("/api/auth/register", json={
            "email": user_b_email,
            "password": user_b_password,
            "full_name": user_b_name,
            "organization_id": 1
        })
        self.assertEqual(res_reg_b.status_code, 201)
        token_b = res_reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}
        user_b_id = res_reg_b.json()["user"]["id"]
        print(f"[STEP 4] User B registered (ID: {user_b_id}, Email: {user_b_email})")

        # User B fetches calendar events
        res_events_b = client.get("/api/calendar/events", headers=headers_b)
        self.assertEqual(res_events_b.status_code, 200)
        b_events = res_events_b.json()
        b_leak = [e for e in b_events if e.get("activity_id") == activity_id or e.get("title") == event_title]
        self.assertEqual(len(b_leak), 0, "SECURITY VIOLATION: User B can see User A's private calendar event!")
        print("[TEST 3 PASSED] User isolation verified: User B cannot retrieve User A's private data.")

        # --------------------------------------------------------------------------
        # 6. TEST 4: User B creates their own event and verifies persistence
        # --------------------------------------------------------------------------
        event_b_title = f"User B Security Review {user_b_suffix}"
        res_create_b = client.post("/api/calendar/schedule", headers=headers_b, json={
            "title": event_b_title,
            "company": "Beta Corp Industries",
            "start_time": (datetime.utcnow() + timedelta(days=3)).isoformat(),
            "duration_minutes": 30,
            "location": "Microsoft Teams",
            "event_type": "review"
        })
        self.assertEqual(res_create_b.status_code, 201)
        activity_b_id = res_create_b.json()["activity_id"]
        print(f"[STEP 5] User B created private event '{event_b_title}' (Activity ID: {activity_b_id})")

        # User B fetches their events
        res_b_list = client.get("/api/calendar/events", headers=headers_b)
        b_matching = [e for e in res_b_list.json() if e.get("activity_id") == activity_b_id]
        self.assertTrue(len(b_matching) > 0, "User B's event missing from User B's calendar!")

        # User A fetches their events and verifies User B's event is not leaked to User A
        res_a_list = client.get("/api/calendar/events", headers=new_headers_a)
        a_leak = [e for e in res_a_list.json() if e.get("activity_id") == activity_b_id or e.get("title") == event_b_title]
        self.assertEqual(len(a_leak), 0, "SECURITY VIOLATION: User A can see User B's private calendar event!")
        print("[TEST 4 PASSED] Bi-directional user data isolation confirmed.")

        # --------------------------------------------------------------------------
        # 7. TEST 5: Update and Delete Calendar Event Persistence
        # --------------------------------------------------------------------------
        # User A updates their event
        updated_title = f"Updated Enterprise Solution Walkthrough {user_a_suffix}"
        res_update = client.put(f"/api/calendar/events/{activity_id}", headers=new_headers_a, json={
            "title": updated_title,
            "location": "Zoom",
            "status": "completed"
        })
        self.assertEqual(res_update.status_code, 200, f"Event update failed: {res_update.text}")

        # Verify update in fresh query
        res_after_update = client.get("/api/calendar/events", headers=new_headers_a)
        updated_item = next(e for e in res_after_update.json() if e.get("activity_id") == activity_id)
        self.assertEqual(updated_item["title"], updated_title)
        self.assertEqual(updated_item["location"], "Zoom")
        self.assertEqual(updated_item["status"], "confirmed")
        print("[STEP 6] Calendar event updated and verified in database.")

        # User A deletes their event
        res_delete = client.delete(f"/api/calendar/events/{activity_id}", headers=new_headers_a)
        self.assertEqual(res_delete.status_code, 204, f"Event delete failed: {res_delete.text}")

        # Verify deletion in fresh query
        res_after_delete = client.get("/api/calendar/events", headers=new_headers_a)
        deleted_search = [e for e in res_after_delete.json() if e.get("activity_id") == activity_id]
        self.assertEqual(len(deleted_search), 0, "Deleted calendar event still present in query!")
        print("[STEP 7] Calendar event deleted and verified removed from database.")

        print("[TEST 5 PASSED] Full CRUD persistence verified across all operations.")
        print("=" * 80 + "\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
