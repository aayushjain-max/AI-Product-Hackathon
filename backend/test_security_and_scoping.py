"""
Automated Test Suite for Security Controls: Rate Limiting, Production Secret Key Enforcement,
and Manager Multi-Tenant Team Isolation Scoping.
Supports both `unittest` and `pytest`.
"""
import os
import sys
import unittest
import asyncio
from unittest.mock import patch
from fastapi import HTTPException

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import engine, SessionLocal, Base
from app.models.organization import Organization, Team
from app.models.user import User, UserRole
from app.models.prospect import Prospect, PipelineStage
from app.services.auth_service import get_secret_key
from app.services.manager_service import get_manager_team_dashboard, verify_team_authorization
from app.rate_limiter import limiter


class TestSecurityAndScoping(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        
        # Organization 1
        org = db.query(Organization).filter_by(id=1).first()
        if not org:
            org = Organization(id=1, name="Apex Cloud Technologies")
            db.add(org)

        # Teams
        team_alpha = db.query(Team).filter_by(id=1).first()
        if not team_alpha:
            team_alpha = Team(id=1, organization_id=1, name="Alpha Sales Squad", manager_id=201)
            db.add(team_alpha)

        team_beta = db.query(Team).filter_by(id=2).first()
        if not team_beta:
            team_beta = Team(id=2, organization_id=1, name="Beta Enterprise Squad", manager_id=202)
            db.add(team_beta)

        # Managers & Admin
        mgr_alpha = db.query(User).filter_by(id=201).first()
        if not mgr_alpha:
            mgr_alpha = User(id=201, email="mgr.alpha@apexcloud.io", hashed_password="pw", full_name="Alpha Manager", role=UserRole.MANAGER, organization_id=1, team_id=1)
            db.add(mgr_alpha)

        mgr_beta = db.query(User).filter_by(id=202).first()
        if not mgr_beta:
            mgr_beta = User(id=202, email="mgr.beta@apexcloud.io", hashed_password="pw", full_name="Beta Manager", role=UserRole.MANAGER, organization_id=1, team_id=2)
            db.add(mgr_beta)

        admin = db.query(User).filter_by(id=200).first()
        if not admin:
            admin = User(id=200, email="admin@apexcloud.io", hashed_password="pw", full_name="System Admin", role=UserRole.ADMIN, organization_id=1)
            db.add(admin)

        db.commit()
        db.close()

    def test_production_secret_key_fails_when_missing(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "production", "SECRET_KEY": ""}):
            with self.assertRaises(RuntimeError) as exc_info:
                get_secret_key()
            self.assertIn("CRITICAL SECURITY CONFIGURATION ERROR", str(exc_info.exception))

    def test_production_secret_key_fails_on_placeholder(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "production", "SECRET_KEY": "crm-super-secret-jwt-signing-key-change-in-production-2026"}):
            with self.assertRaises(RuntimeError) as exc_info:
                get_secret_key()
            self.assertIn("CRITICAL SECURITY CONFIGURATION ERROR", str(exc_info.exception))

    def test_development_secret_key_allows_fallback(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "development", "SECRET_KEY": ""}):
            key = get_secret_key()
            self.assertIsNotNone(key)
            self.assertGreater(len(key), 10)

    def test_manager_team_authorization_scoping(self):
        db = SessionLocal()
        mgr_alpha = db.query(User).filter_by(id=201).first()
        admin = db.query(User).filter_by(id=200).first()

        # Manager Alpha querying Team 1 (their authorized team) -> SUCCESS
        authorized_team = verify_team_authorization(db, mgr_alpha, team_id=1)
        self.assertEqual(authorized_team, 1)

        # Manager Alpha querying Team 2 (unauthorized other team) -> MUST RAISE 403 FORBIDDEN
        with self.assertRaises(HTTPException) as exc_info:
            verify_team_authorization(db, mgr_alpha, team_id=2)
        self.assertEqual(exc_info.exception.status_code, 403)
        self.assertIn("Not authorized", exc_info.exception.detail)

        # Admin querying Team 2 -> SUCCESS
        admin_team = verify_team_authorization(db, admin, team_id=2)
        self.assertEqual(admin_team, 2)

        db.close()

    def test_sliding_window_rate_limiter(self):
        async def run_limiter_test():
            limiter.reset()
            client_key = "test_user_rate_limit_123"

            # Allow up to 3 requests in 10-second window
            for i in range(3):
                allowed, rem, retry_after = await limiter.check_rate_limit(
                    client_key=client_key,
                    tier="auth",
                    max_requests=3,
                    window_seconds=10
                )
                self.assertTrue(allowed)

            # 4th request must be blocked
            allowed, rem, retry_after = await limiter.check_rate_limit(
                client_key=client_key,
                tier="auth",
                max_requests=3,
                window_seconds=10
            )
            self.assertFalse(allowed)
            self.assertEqual(rem, 0)
            self.assertGreater(retry_after, 0)

        asyncio.run(run_limiter_test())


if __name__ == "__main__":
    unittest.main(verbosity=2)
