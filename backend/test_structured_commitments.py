"""
Automated Test Suite for Structured Commitments Extraction, Provenance Tracking,
and Defensive Intent Detection.
Supports both `unittest` and `pytest`.
"""
import os
import sys
import unittest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import engine, SessionLocal, Base
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.user import User, UserRole
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.schemas.ai import ConversationAnalysisAIResult
from app.ai.conversation_analysis import analyze_conversation
from app.services.heuristic_analysis_service import analyze_transcript_heuristics
from app.tasks.process_call import _save_extracted_commitments, _parse_commitment_due_date


class TestStructuredCommitments(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        test_user = db.query(User).filter_by(email="test_comm_rep@apexcloud.io").first()
        if not test_user:
            test_user = User(
                id=101,
                email="test_comm_rep@apexcloud.io",
                hashed_password="hashed_dummy_pw",
                full_name="Commitment Test Rep",
                role=UserRole.SALES_REP,
                organization_id=1
            )
            db.add(test_user)

        test_prospect = db.query(Prospect).filter_by(id=101).first()
        if not test_prospect:
            test_prospect = Prospect(
                id=101,
                organization_id=1,
                owner_id=101,
                first_name="Jane",
                last_name="Doe",
                email="jane.doe@acmetest.com",
                company="Acme Test Corp",
                stage=PipelineStage.QUALIFIED,
                score=70,
                deal_value=50000.0
            )
            db.add(test_prospect)
        db.commit()
        db.close()

    def test_parse_commitment_due_date_truthfulness(self):
        now = datetime(2026, 8, 30, 12, 0, 0)
        
        # Explicit tomorrow
        tomorrow_res = _parse_commitment_due_date("tomorrow", now)
        self.assertIsNotNone(tomorrow_res)
        self.assertEqual((tomorrow_res - now).days, 1)

        # Explicit next week
        week_res = _parse_commitment_due_date("next week", now)
        self.assertIsNotNone(week_res)
        self.assertEqual((week_res - now).days, 7)

        # No date mentioned -> MUST be None, NEVER default to tomorrow!
        self.assertIsNone(_parse_commitment_due_date(None, now))
        self.assertIsNone(_parse_commitment_due_date("", now))
        self.assertIsNone(_parse_commitment_due_date("unspecified", now))
        self.assertIsNone(_parse_commitment_due_date("none", now))
        self.assertIsNone(_parse_commitment_due_date("no date mentioned", now))
        self.assertIsNone(_parse_commitment_due_date("some qualitative phrase", now))

    def test_llm_structured_extraction_with_explicit_date(self):
        db = SessionLocal()
        now = datetime.utcnow()
        
        # Mock LLM result with explicit tomorrow due date and 0.97 confidence
        mock_ai_res = ConversationAnalysisAIResult(
            summary="Sales rep promised to send the enterprise quote tomorrow.",
            sentiment="positive",
            sentiment_score=0.85,
            sentiment_confidence=0.95,
            intent="evaluating_solution",
            key_objections=[],
            action_items=["Send enterprise quote"],
            talk_ratio=0.45,
            recommended_stage=PipelineStage.PROPOSAL,
            important_commitments=["Sales rep promised to send enterprise quote tomorrow"],
            structured_commitments=[{
                "action": "Send enterprise quote",
                "owner": "sales_rep",
                "due_date_str": "tomorrow",
                "confidence": 0.97,
                "evidence": "I will send the enterprise quote tomorrow.",
                "extraction_source": "llm"
            }],
            analysis_mode="llm",
            analysis_model="gpt-4o-mini",
            confidence=0.95
        )

        created = _save_extracted_commitments(
            db=db,
            ai_res=mock_ai_res,
            prospect_id=101,
            organization_id=1,
            user_id=101,
            call_id=501
        )

        self.assertEqual(len(created), 1)
        c = created[0]
        self.assertEqual(c.action, "Send enterprise quote")
        self.assertEqual(c.extraction_source, "llm")
        self.assertIsNotNone(c.due_date)
        self.assertGreaterEqual((c.due_date - now).days, 0)
        self.assertEqual(c.confidence, 0.97)
        db.close()

    def test_llm_structured_extraction_without_date(self):
        db = SessionLocal()
        
        # Mock LLM result with NO due date
        mock_ai_res = ConversationAnalysisAIResult(
            summary="Sales rep agreed to send the product whitepaper.",
            sentiment="positive",
            sentiment_score=0.80,
            intent="evaluating_solution",
            action_items=["Send product whitepaper"],
            important_commitments=["Send product whitepaper"],
            structured_commitments=[{
                "action": "Send product whitepaper",
                "owner": "sales_rep",
                "due_date_str": None,  # No explicit timeframe
                "confidence": 0.91,
                "evidence": "I will email you the whitepaper.",
                "extraction_source": "llm"
            }],
            analysis_mode="llm",
            analysis_model="gpt-4o-mini",
            confidence=0.92
        )

        created = _save_extracted_commitments(
            db=db,
            ai_res=mock_ai_res,
            prospect_id=101,
            organization_id=1,
            user_id=101,
            call_id=502
        )

        self.assertEqual(len(created), 1)
        c = created[0]
        self.assertEqual(c.action, "Send product whitepaper")
        self.assertEqual(c.extraction_source, "llm")
        # MUST be None because no date was mentioned!
        self.assertIsNone(c.due_date)
        self.assertEqual(c.confidence, 0.91)
        db.close()

    def test_rejection_interaction_suppresses_commitments(self):
        rejection_text = "Thanks for your time, but we have decided not to move forward and selected another vendor."
        res = analyze_transcript_heuristics(rejection_text, source_type="call")
        
        self.assertEqual(res.intent, "rejection")
        self.assertEqual(res.recommended_stage, PipelineStage.CLOSED_LOST)
        self.assertEqual(res.sentiment, "negative")
        self.assertEqual(len(res.structured_commitments), 0)
        self.assertEqual(len(res.important_commitments), 0)

    def test_heuristic_fallback_tags_source_truthfully(self):
        transcript = "Could you please send over the enterprise pricing? Rep: Yes, we can prepare that."
        res = analyze_transcript_heuristics(transcript, source_type="call", fallback_reason="OFFLINE_TEST")
        
        self.assertEqual(res.analysis_mode, "heuristic")
        self.assertEqual(res.fallback_reason, "OFFLINE_TEST")
        self.assertGreater(len(res.structured_commitments), 0)
        for sc in res.structured_commitments:
            self.assertEqual(sc.get("extraction_source"), "fallback")
            self.assertIsNotNone(sc.get("confidence"))
            # Confidence must match heuristic confidence (0.85), not fake 0.92
            self.assertEqual(sc.get("confidence"), 0.85)

    def test_malformed_llm_json_graceful_recovery(self):
        async def run_async_test():
            with patch("app.ai.client.ai_client.generate_json", new=AsyncMock(return_value=({}, "heuristic", "mock", "PARSE_ERROR: Invalid JSON", 0.80))):
                res = await analyze_conversation("Let's discuss pricing next week.", source_type="call")
                self.assertEqual(res.analysis_mode, "heuristic")
                self.assertIsNotNone(res.fallback_reason)
                self.assertIn("PARSE_ERROR", res.fallback_reason)

        asyncio.run(run_async_test())


if __name__ == "__main__":
    unittest.main(verbosity=2)
