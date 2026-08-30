"""
Comprehensive Test Suite for Call Analysis Pipeline:
1. Real Speech-to-Text Transcription Service
2. LLM-First Sales Intelligence Extraction
3. Fallback Heuristic Analysis
4. Provenance Metadata Tracking
5. API Endpoints & Background Pipeline
"""
import os
import io
import sys
import json
import asyncio
import unittest
from unittest.mock import patch, MagicMock, AsyncMock

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.models.prospect import Prospect
from app.models.call import Call
from app.models.prospect_file import ProspectFile
from app.services.transcription_service import (
    TranscriptionService,
    TranscriptionResult,
    TranscriptionError,
    TranscriptionUnavailableError,
    TranscriptionValidationError
)
from app.services.call_analysis_service import analyze_call_transcript
from app.services.heuristic_analysis_service import analyze_transcript_heuristics
from app.tasks.process_call import process_prospect_file_pipeline


class TestCallAnalysisPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from app.migrations import run_migrations
        Base.metadata.create_all(bind=engine)
        run_migrations(engine)

        cls.client = TestClient(app)
        # Login to get authorization header
        res = cls.client.post(
            "/api/auth/login",
            data={"username": "alex.mercer@apexcloud.io", "password": "admin123"}
        )
        if res.status_code != 200:
            res = cls.client.post(
                "/api/auth/login",
                data={"username": "sarah.chen@apexcloud.io", "password": "admin123"}
            )
        assert res.status_code == 200, f"Login failed: {res.text}"
        cls.token = res.json()["access_token"]
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def setUp(self):
        self.test_audio_path = os.path.join(os.path.dirname(__file__), "test_sample.mp3")
        with open(self.test_audio_path, "wb") as f:
            f.write(b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x00" * 1024)

    def tearDown(self):
        if os.path.exists(self.test_audio_path):
            os.remove(self.test_audio_path)

    # -------------------------------------------------------------------------
    # TEST 1: Valid audio -> real transcription service is called
    # -------------------------------------------------------------------------
    def test_01_valid_audio_calls_real_transcription_service(self):
        service = TranscriptionService()
        service.api_key = "test_transcription_key"
        service.provider = "openai"
        service.mode = "real"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "text": "Hello, we are evaluating your CRM platform for our 20 reps. Budget is approved for 35k.",
            "language": "en",
            "duration": 42.5
        }

        async def run_test():
            with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
                mock_post.return_value = mock_response
                result = await service.transcribe_audio_file(self.test_audio_path)
                
                self.assertIsInstance(result, TranscriptionResult)
                self.assertIn("evaluating your CRM", result.transcript)
                self.assertEqual(result.is_mock, False)
                self.assertEqual(result.duration_seconds, 42.5)
                self.assertEqual(mock_post.call_count, 1)

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 2: Transcription failure / missing API key -> fails cleanly
    # -------------------------------------------------------------------------
    def test_02_transcription_failure_raises_cleanly(self):
        service = TranscriptionService()
        service.api_key = ""  # No key configured
        service.mode = "real"

        async def run_test():
            with self.assertRaises(TranscriptionUnavailableError) as ctx:
                await service.transcribe_audio_file(self.test_audio_path)
            self.assertIn("Transcription unavailable", str(ctx.exception))

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 3: LLM configured -> LLM analysis is attempted first
    # -------------------------------------------------------------------------
    def test_03_llm_configured_attempted_first(self):
        sample_transcript = "Rep: Hi, we are reviewing your proposal. Client: We have approved budget for $50k."
        
        async def run_test():
            with patch("app.ai.client.ai_client.get_active_provider") as mock_provider, \
                 patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
                
                mock_provider.return_value = ("openai", "gpt-4o-mini", "test-key", "https://api.openai.com/v1")
                mock_resp = MagicMock()
                mock_resp.status_code = 200
                mock_resp.json.return_value = {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "summary": "Client approved $50k budget for CRM deployment.",
                                "sentiment": "positive",
                                "sentiment_score": 0.95,
                                "sentiment_confidence": 0.98,
                                "topics": ["Pricing", "Budget Approval"],
                                "intent": "ready_to_buy",
                                "buying_signals": ["Approved $50k budget"],
                                "objections": [],
                                "pain_points": ["Legacy system bottlenecks"],
                                "action_items": ["Send MSA and invoice"],
                                "recommended_follow_up": "Deliver MSA within 24h",
                                "follow_up_urgency": "critical",
                                "important_commitments": ["Client confirmed executive sign-off"],
                                "talk_ratio": 0.40,
                                "recommended_stage": "proposal"
                            })
                        }
                    }]
                }
                mock_post.return_value = mock_resp

                res = await analyze_call_transcript(sample_transcript)
                self.assertEqual(res.analysis_mode, "llm")
                self.assertEqual(res.model, "gpt-4o-mini")
                self.assertEqual(res.sentiment, "positive")
                self.assertIn("Budget Approval", res.key_topics)
                self.assertIn("Send MSA and invoice", res.action_items)

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 4: LLM succeeds -> analysis_mode == "llm"
    # -------------------------------------------------------------------------
    def test_04_llm_success_populates_provenance(self):
        sample_transcript = "Sales conversation regarding enterprise compliance."
        
        async def run_test():
            with patch("app.ai.client.ai_client.generate_json", new_callable=AsyncMock) as mock_gen:
                mock_gen.return_value = (
                    {
                        "summary": "Enterprise security and SOC2 review.",
                        "sentiment": "positive",
                        "sentiment_score": 0.90,
                        "sentiment_confidence": 0.94,
                        "topics": ["Security & SOC2"],
                        "intent": "evaluating_compliance",
                        "buying_signals": ["Requested security audit report"],
                        "objections": ["Need vendor SOC2 report"],
                        "pain_points": ["Compliance requirements"],
                        "action_items": ["Send SOC2 Type II report"],
                        "recommended_follow_up": "Send compliance package",
                        "follow_up_urgency": "high"
                    },
                    "llm",
                    "gpt-4o-mini",
                    None,
                    0.94
                )

                result = await analyze_call_transcript(sample_transcript)
                self.assertEqual(result.analysis_mode, "llm")
                self.assertEqual(result.model, "gpt-4o-mini")
                self.assertIsNone(result.fallback_reason)
                self.assertGreaterEqual(result.confidence, 0.75)

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 5: LLM unavailable (no API key) -> heuristic fallback runs
    # -------------------------------------------------------------------------
    def test_05_llm_unavailable_runs_heuristic_fallback(self):
        sample_transcript = (
            "Sales Rep: How is your team handling lead tracking? "
            "Client: It is too manual and expensive, but we are interested in scheduling a demo. Our budget is $25k."
        )

        async def run_test():
            with patch.dict(os.environ, {"LLM_API_KEY": "", "OPENAI_API_KEY": "", "GEMINI_API_KEY": ""}):
                result = await analyze_call_transcript(sample_transcript)
                self.assertEqual(result.analysis_mode, "heuristic")
                self.assertEqual(result.model, "crm-deterministic-engine")
                self.assertIsNotNone(result.fallback_reason)
                self.assertIn("Pricing", "".join(result.key_topics))
                self.assertTrue(len(result.action_items) > 0)

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 6: LLM fails (network/exception) -> heuristic fallback runs
    # -------------------------------------------------------------------------
    def test_06_llm_failure_triggers_heuristic_fallback(self):
        sample_transcript = "Client: We need API integrations with Salesforce and have a $30,000 budget."

        async def run_test():
            with patch("app.ai.client.ai_client.generate_json", new_callable=AsyncMock) as mock_gen:
                mock_gen.return_value = ({}, "heuristic", "gpt-4o-mini", "OPENAI_HTTP_500: Internal Server Error", 0.85)

                result = await analyze_call_transcript(sample_transcript)
                self.assertEqual(result.analysis_mode, "heuristic")
                self.assertIn("OPENAI_HTTP_500", result.fallback_reason)
                self.assertIn("API & Systems Integration", result.key_topics)

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 7: Fallback result -> analysis_mode == "heuristic"
    # -------------------------------------------------------------------------
    def test_07_fallback_result_correct_provenance(self):
        result = analyze_transcript_heuristics(
            "Client: The quote looks too expensive compared to our current vendor.",
            fallback_reason="OFFLINE_TEST"
        )
        self.assertEqual(result.analysis_mode, "heuristic")
        self.assertEqual(result.model, "crm-deterministic-engine")
        self.assertEqual(result.fallback_reason, "OFFLINE_TEST")
        self.assertEqual(result.sentiment, "negative")

    # -------------------------------------------------------------------------
    # TEST 8: No API key -> system does NOT fabricate an AI result
    # -------------------------------------------------------------------------
    def test_08_no_api_key_does_not_claim_llm(self):
        async def run_test():
            with patch.dict(os.environ, {"LLM_API_KEY": "", "OPENAI_API_KEY": "", "GEMINI_API_KEY": ""}):
                result = await analyze_call_transcript("Short conversation transcript.")
                self.assertNotEqual(result.analysis_mode, "llm")
                self.assertEqual(result.analysis_mode, "heuristic")

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 9: POST /api/calls/upload API endpoint
    # -------------------------------------------------------------------------
    def test_09_api_calls_upload_endpoint(self):
        audio_content = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x00" * 512
        
        with patch("app.services.transcription_service.transcription_service.transcribe_audio_file", new_callable=AsyncMock) as mock_trans:
            mock_trans.return_value = TranscriptionResult(
                transcript="Prospect: We are very interested in Nexus CRM for our 15 sales reps. Budget is approved for $40,000.",
                language="en",
                duration_seconds=120.0,
                model="whisper-1"
            )

            files = {"file": ("discovery_call.mp3", io.BytesIO(audio_content), "audio/mpeg")}
            data = {"title": "Discovery Call: Alpha Corp"}

            response = self.client.post(
                "/api/calls/upload",
                files=files,
                data=data,
                headers=self.headers
            )

            self.assertEqual(response.status_code, 201, f"Upload failed: {response.text}")
            res_json = response.json()
            self.assertEqual(res_json["status"], "completed")
            self.assertIn("approved for $40,000", res_json["transcript"])
            self.assertIn("analysis", res_json)
            self.assertIn("analysis_mode", res_json["analysis"])
            self.assertIn("call", res_json)
            self.assertEqual(res_json["call"]["duration_seconds"], 120)

    # -------------------------------------------------------------------------
    # TEST 10: Background file processing pipeline without fake transcripts
    # -------------------------------------------------------------------------
    def test_10_background_file_processing_pipeline(self):
        db = SessionLocal()
        try:
            prospect = Prospect(
                first_name="Pipeline",
                last_name="Prospect",
                email="pipeline.test@company.com",
                company="Pipeline Co",
                organization_id=1,
                owner_id=1
            )
            db.add(prospect)
            db.commit()
            db.refresh(prospect)

            p_file = ProspectFile(
                organization_id=prospect.organization_id,
                prospect_id=prospect.id,
                user_id=prospect.owner_id or 1,
                file_name="client_interview.mp3",
                file_type="audio/mp3",
                file_path=self.test_audio_path,
                size_bytes=1024,
                processing_status="uploaded"
            )
            db.add(p_file)
            db.commit()
            db.refresh(p_file)

            async def run_pipeline():
                with patch("app.services.transcription_service.transcription_service.transcribe_audio_file", new_callable=AsyncMock) as mock_trans:
                    mock_trans.return_value = TranscriptionResult(
                        transcript="Real transcribed speech: Client requested pricing proposal for 25 seats.",
                        language="en",
                        duration_seconds=95.0,
                        model="whisper-1"
                    )

                    await process_prospect_file_pipeline(p_file.id)

            asyncio.run(run_pipeline())

            db.expire_all()
            db.refresh(p_file)
            self.assertEqual(p_file.processing_status, "completed")

            # Check that Call record was created with actual transcript
            call_rec = db.query(Call).filter(Call.prospect_id == prospect.id).order_by(Call.id.desc()).first()
            self.assertIsNotNone(call_rec)
            self.assertIn("Real transcribed speech", call_rec.transcript)
            self.assertNotIn("Sales Rep: Hello", call_rec.transcript)
            self.assertEqual(call_rec.duration_seconds, 95)

        finally:
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
