import os
import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from app.main import app
from app.ai.client import resolve_model, ai_client
from app.services.transcription_service import transcription_service
from app.ai.conversation_analysis import analyze_conversation
from app.ai.priority import calculate_lead_priority
from app.ai.next_action import suggest_next_action
from app.models.prospect import Prospect, PipelineStage, PriorityLevel

client = TestClient(app)


@pytest.fixture
def auth_headers():
    # Login as default test admin
    res = client.post("/api/auth/login", data={"username": "alex.mercer@apexcloud.io", "password": "admin123"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestModelRouting:
    """
    Test suite verifying strict LLM provider resolution, request header & payload routing,
    error propagation without silent fallback, and STT pipeline model selection.
    """

    def test_resolve_model_mappings(self):
        """Verify resolve_model correctly maps model names to provider and target models."""
        # 1. Gemini
        prov, mod, _, _ = resolve_model("gemini")
        assert prov == "gemini"
        assert "gemini" in mod.lower()

        # 2. Local
        prov, mod, _, _ = resolve_model("local")
        assert prov == "local"
        assert mod == "llama3"

        # 3. OpenAI
        prov, mod, _, _ = resolve_model("openai")
        assert prov == "openai"
        assert "gpt" in mod.lower()

        # 4. Heuristic
        prov, mod, _, _ = resolve_model("heuristic")
        assert prov == "heuristic"
        assert mod == "crm-deterministic-engine"

    @pytest.mark.asyncio
    async def test_1_gemini_routing(self):
        """Test 1: Select Gemini -> Trigger AI action -> Verify Gemini provider and model are used."""
        with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gemini:
            mock_gemini.return_value = (
                {
                    "summary": "Gemini extracted summary",
                    "sentiment": "positive",
                    "intent": "high_interest",
                    "deal_outcome": "positive_advancement",
                    "key_objections": [],
                    "action_items": ["Send contract"],
                    "competitors_mentioned": [],
                    "budget": "$100k",
                    "timeline": "immediate",
                    "confidence": 0.95
                },
                None,
                0.95
            )

            result = await analyze_conversation(
                content="Customer loves the demo and requested formal proposal.",
                source_type="call",
                selected_model="gemini",
                allow_fallback=False
            )

            assert mock_gemini.called
            assert result.analysis_mode == "llm"
            assert "gemini" in result.analysis_model.lower()
            assert result.sentiment == "positive"
            assert result.deal_outcome == "positive_advancement"

    @pytest.mark.asyncio
    async def test_2_local_routing(self):
        """Test 2: Select Local -> Verify Local LLM provider and URL are used."""
        with patch.object(ai_client, "_call_local", new_callable=AsyncMock) as mock_local:
            mock_local.return_value = (
                {
                    "summary": "Local model extracted summary",
                    "sentiment": "neutral",
                    "intent": "discovery",
                    "deal_outcome": "information_exchange",
                    "key_objections": ["Pricing"],
                    "action_items": ["Follow up next Tuesday"],
                    "competitors_mentioned": [],
                    "budget": None,
                    "timeline": "Q4",
                    "confidence": 0.88
                },
                None,
                0.88
            )

            result = await analyze_conversation(
                content="Discussed general features and pricing schedule.",
                source_type="call",
                selected_model="local",
                allow_fallback=False
            )

            assert mock_local.called
            assert result.analysis_mode == "llm"
            assert result.analysis_model == "llama3"
            assert result.sentiment == "neutral"

    def test_3_dynamic_model_switching_via_api(self, auth_headers):
        """Test 3: Model switching dynamically per request via payload and X-AI-Model header."""
        # 3a. Via request body with model="gemini"
        with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gemini:
            mock_gemini.return_value = (
                {
                    "summary": "Gemini analyzed call",
                    "sentiment": "positive",
                    "intent": "high_interest",
                    "deal_outcome": "positive_advancement",
                    "action_items": [],
                    "confidence": 0.95
                },
                None,
                0.95
            )

            res = client.post(
                "/api/ai/analyze-call",
                headers=auth_headers,
                json={"transcript": "We are ready to sign.", "model": "gemini", "allow_fallback": False}
            )
            assert res.status_code == 200
            assert mock_gemini.called
            data = res.json()
            assert "gemini" in data["analysis_model"].lower()

        # 3b. Via X-AI-Model header with "local"
        with patch.object(ai_client, "_call_local", new_callable=AsyncMock) as mock_local:
            mock_local.return_value = (
                {
                    "summary": "Local analyzed call",
                    "sentiment": "neutral",
                    "intent": "discovery",
                    "deal_outcome": "information_exchange",
                    "action_items": [],
                    "confidence": 0.85
                },
                None,
                0.85
            )

            headers_with_model = {**auth_headers, "X-AI-Model": "local"}
            res = client.post(
                "/api/ai/analyze-call",
                headers=headers_with_model,
                json={"transcript": "Evaluating options.", "allow_fallback": False}
            )
            assert res.status_code == 200
            assert mock_local.called
            data = res.json()
            assert data["analysis_model"] == "llama3"

    def test_4_gemini_missing_api_key_raises_error(self, auth_headers):
        """Test 4: Gemini missing API key returns clear HTTP 400 error without silent fallback."""
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            res = client.post(
                "/api/ai/analyze-call",
                headers=auth_headers,
                json={"transcript": "Testing missing key", "model": "gemini", "allow_fallback": False}
            )
            # Must return HTTP 400 Bad Request with clear message
            assert res.status_code == 400
            assert "Gemini API key is not configured" in res.json()["detail"]

    def test_5_network_failure_raises_error(self, auth_headers):
        """Test 5: Upstream API failure returns clear HTTP 502/503 error without silent fallback."""
        with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gemini:
            mock_gemini.side_effect = RuntimeError("Gemini API upstream timeout: 504 Gateway Timeout")

            res = client.post(
                "/api/ai/analyze-call",
                headers=auth_headers,
                json={"transcript": "Testing upstream timeout", "model": "gemini", "allow_fallback": False}
            )
            # Must return HTTP 502 Bad Gateway
            assert res.status_code == 502
            assert "Gemini API upstream timeout" in res.json()["detail"]

    def test_6_stt_model_selection(self):
        """Test 6: STT speech-to-text dynamically resolves provider based on selected model."""
        # 6a. Gemini STT
        cfg_gemini = transcription_service.get_config(selected_model="gemini")
        assert cfg_gemini["provider"] == "gemini"

        # 6b. Local / Faster-Whisper STT
        cfg_local = transcription_service.get_config(selected_model="local")
        assert cfg_local["provider"] in ["faster-whisper", "faster_whisper", "whisper_local"]

        # 6c. OpenAI STT
        cfg_openai = transcription_service.get_config(selected_model="openai")
        assert cfg_openai["provider"] == "openai"
