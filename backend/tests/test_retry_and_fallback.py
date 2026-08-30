import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from app.ai.client import AIClient


@pytest.mark.asyncio
async def test_llm_first_request_succeeds():
    client = AIClient()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": '{"summary": "Deal discussion", "confidence": 0.88}'}}]
    }

    with patch.object(client, "get_active_provider", return_value=("openai", "gpt-4o-mini", "mock_key", "https://api.openai.com/v1")):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            res, mode, model, fallback, conf = await client.generate_json("test prompt")
            assert mode == "llm"
            assert res.get("summary") == "Deal discussion"
            assert mock_post.call_count == 1
            assert fallback is None


@pytest.mark.asyncio
async def test_llm_retry_on_429_succeeds():
    client = AIClient()
    mock_429 = MagicMock()
    mock_429.status_code = 429
    mock_429.text = "Rate limit exceeded"

    mock_200 = MagicMock()
    mock_200.status_code = 200
    mock_200.json.return_value = {
        "choices": [{"message": {"content": '{"summary": "Rate limit recovered"}'}}]
    }

    with patch.object(client, "get_active_provider", return_value=("openai", "gpt-4o-mini", "mock_key", "https://api.openai.com/v1")):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_429, mock_200]
            with patch("asyncio.sleep", new_callable=AsyncMock):
                res, mode, model, fallback, conf = await client.generate_json("test prompt")
                assert mode == "llm"
                assert res.get("summary") == "Rate limit recovered"
                assert mock_post.call_count == 2
                assert fallback is None


@pytest.mark.asyncio
async def test_llm_retry_on_500_succeeds():
    client = AIClient()
    mock_500 = MagicMock()
    mock_500.status_code = 500
    mock_500.text = "Internal Server Error"

    mock_200 = MagicMock()
    mock_200.status_code = 200
    mock_200.json.return_value = {
        "choices": [{"message": {"content": '{"summary": "Server recovered"}'}}]
    }

    with patch.object(client, "get_active_provider", return_value=("openai", "gpt-4o-mini", "mock_key", "https://api.openai.com/v1")):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_500, mock_200]
            with patch("asyncio.sleep", new_callable=AsyncMock):
                res, mode, model, fallback, conf = await client.generate_json("test prompt")
                assert mode == "llm"
                assert res.get("summary") == "Server recovered"
                assert mock_post.call_count == 2


@pytest.mark.asyncio
async def test_llm_retry_failure_falls_back_to_heuristic():
    client = AIClient()
    mock_503 = MagicMock()
    mock_503.status_code = 503
    mock_503.text = "Service Unavailable"

    with patch.object(client, "get_active_provider", return_value=("openai", "gpt-4o-mini", "mock_key", "https://api.openai.com/v1")):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_503, mock_503]
            with patch("asyncio.sleep", new_callable=AsyncMock):
                res, mode, model, fallback, conf = await client.generate_json("test prompt", allow_fallback=True)
                assert mode == "heuristic"
                assert "503" in str(fallback)
                assert mock_post.call_count == 2  # Exactly 1 initial + 1 retry


@pytest.mark.asyncio
async def test_llm_non_retryable_401_no_retry():
    client = AIClient()
    mock_401 = MagicMock()
    mock_401.status_code = 401
    mock_401.text = "Unauthorized: Invalid API Key"

    with patch.object(client, "get_active_provider", return_value=("openai", "gpt-4o-mini", "mock_key", "https://api.openai.com/v1")):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_401
            res, mode, model, fallback, conf = await client.generate_json("test prompt", allow_fallback=True)
            assert mode == "heuristic"
            assert "401" in str(fallback)
            assert mock_post.call_count == 1  # No retry for 401
