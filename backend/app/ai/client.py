import os
import json
import time
import re
import asyncio
import logging
from typing import Dict, Any, Optional, Tuple
from dotenv import load_dotenv

# Ensure environment variables are fresh
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
load_dotenv()

logger = logging.getLogger("nexus.ai")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30.0"))
RETRY_BACKOFF_SECONDS = float(os.getenv("LLM_RETRY_BACKOFF_SECONDS", "1.0"))

_invalid_auth_cache: Dict[str, float] = {}


def resolve_model(selected_model: Optional[str] = None) -> Tuple[str, str, str, str]:
    """
    Centralized model-provider resolver.
    Maps a selected model string or fallback environment config to:
    (provider_name, actual_model_name, api_key, base_url)

    Safe logging is performed:
    Selected model: <selected_model>
    Provider: <Provider>
    Actual model: <actual_model_name>
    """
    sel = (selected_model or "").strip()
    sel_lower = sel.lower()

    provider = "heuristic"
    model_name = "crm-deterministic-engine"
    api_key = ""
    base_url = ""

    if sel_lower:
        # 1. Gemini routing
        if "gemini" in sel_lower or "google" in sel_lower:
            provider = "gemini"
            # Extract specific model if provided
            if re.search(r"gemini-[0-9\.]+(-[a-z0-9]+)?", sel_lower):
                m = re.search(r"(gemini-[0-9\.]+(-[a-z0-9]+)?)", sel_lower)
                model_name = m.group(1) if m else "gemini-2.5-flash"
            else:
                model_name = os.getenv("GEMINI_MODEL") or os.getenv("LLM_MODEL") or "gemini-2.5-flash"
            api_key = os.getenv("GEMINI_API_KEY", "")
            base_url = os.getenv("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com"

        # 2. Local Model routing (Ollama / Local LLM / Llama / Mistral / Qwen)
        elif any(k in sel_lower for k in ["local", "ollama", "llama", "mistral", "qwen", "phi"]):
            provider = "local"
            if any(k in sel_lower for k in ["llama", "mistral", "qwen", "phi"]):
                m = re.search(r"([a-z0-9\_\-\:\.]+)", sel_lower)
                model_name = m.group(1) if m else "llama3"
            else:
                model_name = os.getenv("LOCAL_LLM_MODEL") or os.getenv("OLLAMA_MODEL") or "llama3"
            api_key = os.getenv("LOCAL_LLM_API_KEY") or "ollama"
            base_url = (os.getenv("LOCAL_LLM_URL") or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434/v1").rstrip("/")

        # 3. OpenAI routing
        elif any(k in sel_lower for k in ["openai", "gpt", "o1", "o3"]):
            provider = "openai"
            if "gpt-" in sel_lower or "o1" in sel_lower or "o3" in sel_lower:
                m = re.search(r"(gpt-[a-z0-9\.\-]+|o1-[a-z0-9\-]+|o3-[a-z0-9\-]+)", sel_lower)
                model_name = m.group(1) if m else "gpt-4o-mini"
            else:
                model_name = os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL") or "gpt-4o-mini"
            api_key = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY", "")
            base_url = (os.getenv("OPENAI_BASE_URL") or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")

        # 4. Deterministic Heuristic Engine
        elif any(k in sel_lower for k in ["heuristic", "rule", "deterministic"]):
            provider = "heuristic"
            model_name = "crm-deterministic-engine"
            api_key = ""
            base_url = ""

        else:
            # Check if matching any known provider name
            provider = sel_lower
            model_name = sel
            api_key = os.getenv("LLM_API_KEY", "")
            base_url = os.getenv("LLM_BASE_URL", "")

    else:
        # Default environment based resolution
        analysis_mode = os.getenv("ANALYSIS_MODE", "llm").lower()
        if analysis_mode == "heuristic":
            provider = "heuristic"
            model_name = "crm-deterministic-engine"
        else:
            ai_provider = os.getenv("AI_PROVIDER", "gemini").lower()
            gemini_key = os.getenv("GEMINI_API_KEY", "")
            openai_key = os.getenv("OPENAI_API_KEY", "") or os.getenv("LLM_API_KEY", "")

            if ai_provider == "gemini":
                if gemini_key:
                    provider = "gemini"
                    model_name = os.getenv("GEMINI_MODEL") or os.getenv("LLM_MODEL") or "gemini-2.5-flash"
                    api_key = gemini_key
                    base_url = os.getenv("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com"
                else:
                    provider = "heuristic"
                    model_name = "crm-deterministic-engine"
            elif ai_provider in ["local", "ollama"]:
                provider = "local"
                model_name = os.getenv("LOCAL_LLM_MODEL") or os.getenv("OLLAMA_MODEL") or "llama3"
                api_key = os.getenv("LOCAL_LLM_API_KEY") or "ollama"
                base_url = (os.getenv("LOCAL_LLM_URL") or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434/v1").rstrip("/")
            elif ai_provider == "openai":
                if openai_key:
                    provider = "openai"
                    model_name = os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL") or "gpt-4o-mini"
                    api_key = openai_key
                    base_url = (os.getenv("OPENAI_BASE_URL") or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
                else:
                    provider = "heuristic"
                    model_name = "crm-deterministic-engine"
            elif ai_provider == "auto":
                if gemini_key:
                    provider = "gemini"
                    model_name = os.getenv("GEMINI_MODEL") or os.getenv("LLM_MODEL") or "gemini-2.5-flash"
                    api_key = gemini_key
                    base_url = os.getenv("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com"
                elif openai_key:
                    provider = "openai"
                    model_name = os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL") or "gpt-4o-mini"
                    api_key = openai_key
                    base_url = (os.getenv("OPENAI_BASE_URL") or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
                else:
                    provider = "heuristic"
                    model_name = "crm-deterministic-engine"
            else:
                provider = "heuristic"
                model_name = "crm-deterministic-engine"

    # Safe Server-Side Logging (Never logs secrets or sensitive content)
    logger.info("[ROUTER] Selected model: %s | Provider: %s | Actual model: %s",
                sel or "(environment default)", provider.capitalize(), model_name)

    return provider, model_name, api_key, base_url


class AIClient:
    """
    Unified Production AI engine client with explicit provider routing.
    Features:
    - Centralized dynamic provider resolution (Gemini, Local LLM/Ollama, OpenAI, Heuristic)
    - Exponential backoff retry (one retry) for transient errors (429, 500, 502, 503, 504, timeouts)
    - Non-retryable error handling (400, 401, 403, 404 immediately raise without retry)
    - Circuit breaker for invalid API keys to prevent repeated network delays
    - Dynamic confidence reporting without fixed constants
    - Strict error propagation: No silent fallback when specific provider is requested
    """

    def get_active_provider(self, selected_model: Optional[str] = None) -> Tuple[str, str, str, str]:
        """
        Returns (provider_name, model_name, api_key, base_url) resolved via resolve_model.
        """
        return resolve_model(selected_model)

    async def _call_openai(
        self,
        api_key: str,
        base_url: str,
        model_name: str,
        prompt: str,
        system_prompt: str,
        temperature: float
    ) -> Tuple[Dict[str, Any], Optional[str], Optional[float]]:
        """
        Executes OpenAI chat completion with 1 retry on retryable transient errors.
        """
        import httpx

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt + " Return strictly valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": temperature
        }

        last_error = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
                    response = await client.post(url, headers=headers, json=payload)
                    
                    if response.status_code == 200:
                        data = response.json()
                        content = data["choices"][0]["message"]["content"]
                        parsed = json.loads(content)
                        reported_conf = None
                        if isinstance(parsed, dict) and "confidence" in parsed:
                            try:
                                reported_conf = float(parsed["confidence"])
                            except Exception:
                                pass
                        return parsed, None, reported_conf

                    elif response.status_code in RETRYABLE_STATUS_CODES and attempt == 0:
                        last_error = f"OPENAI_HTTP_{response.status_code}: {response.text[:100]}"
                        logger.warning("Transient LLM error (%s). Retrying in %.1fs (attempt 1/1)...", last_error, RETRY_BACKOFF_SECONDS)
                        await asyncio.sleep(RETRY_BACKOFF_SECONDS)
                        continue
                    else:
                        if response.status_code == 404:
                            last_error = f"Configured OpenAI model '{model_name}' is unavailable. Please update the model configuration."
                        elif response.status_code in [401, 403]:
                            last_error = f"OpenAI authentication failed (HTTP {response.status_code}): Invalid or expired API key."
                            _invalid_auth_cache["openai"] = time.time() + 60.0
                        else:
                            last_error = f"OPENAI_HTTP_{response.status_code}: {response.text[:100]}"
                        break

            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as net_err:
                last_error = f"OPENAI_NETWORK_ERROR: {str(net_err)[:100]}"
                if attempt == 0:
                    logger.warning("Transient network error (%s). Retrying in %.1fs (attempt 1/1)...", last_error, RETRY_BACKOFF_SECONDS)
                    await asyncio.sleep(RETRY_BACKOFF_SECONDS)
                    continue
                break
            except Exception as e:
                last_error = f"OPENAI_EXCEPTION: {str(e)[:100]}"
                break

        return {}, last_error, None

    async def _call_local(
        self,
        api_key: str,
        base_url: str,
        model_name: str,
        prompt: str,
        system_prompt: str,
        temperature: float
    ) -> Tuple[Dict[str, Any], Optional[str], Optional[float]]:
        """
        Executes Local LLM (Ollama / LocalAI / vLLM) chat completion via OpenAI-compatible endpoint.
        """
        import httpx

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key or 'ollama'}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt + " Return strictly valid JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": temperature
        }

        try:
            async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, json=payload)
                if response.status_code == 200:
                    data = response.json()
                    content = data["choices"][0]["message"]["content"]
                    cleaned = re.sub(r"^```json\s*|```\s*$", "", content.strip(), flags=re.MULTILINE)
                    parsed = json.loads(cleaned)
                    reported_conf = None
                    if isinstance(parsed, dict) and "confidence" in parsed:
                        try:
                            reported_conf = float(parsed["confidence"])
                        except Exception:
                            pass
                    return parsed, None, reported_conf
                else:
                    return {}, f"LOCAL_LLM_HTTP_{response.status_code}: {response.text[:150]}", None
        except httpx.ConnectError:
            return {}, f"Local LLM service is unavailable at {base_url}. Please ensure Ollama or local LLM server is running.", None
        except Exception as e:
            return {}, f"LOCAL_LLM_ERROR: {str(e)[:150]}", None

    async def _call_gemini(
        self,
        api_key: str,
        base_url: str,
        model_name: str,
        prompt: str,
        system_prompt: str,
        temperature: float
    ) -> Tuple[Dict[str, Any], Optional[str], Optional[float]]:
        """
        Executes Google Gemini generateContent with 1 retry on retryable transient errors.
        """
        import httpx

        url = f"{base_url}/v1beta/models/{model_name}:generateContent"
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json"
        }
        payload = {
            "contents": [{
                "parts": [{
                    "text": f"{system_prompt}\n\nTask Instructions:\n{prompt}\n\nStrict requirement: Output valid raw JSON only, no markdown code blocks."
                }]
            }],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json"
            }
        }

        last_error = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
                    response = await client.post(url, headers=headers, params={"key": api_key}, json=payload)
                    
                    if response.status_code == 200:
                        data = response.json()
                        candidates = data.get("candidates", [])
                        if not candidates:
                            return {}, "Gemini API returned no response candidates", None
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if not parts:
                            return {}, "Gemini API returned empty response parts", None
                        text = parts[0].get("text", "")
                        cleaned = re.sub(r"^```json\s*|```\s*$", "", text.strip(), flags=re.MULTILINE)
                        parsed = json.loads(cleaned)
                        reported_conf = None
                        if isinstance(parsed, dict) and "confidence" in parsed:
                            try:
                                reported_conf = float(parsed["confidence"])
                            except Exception:
                                pass
                        return parsed, None, reported_conf

                    elif response.status_code in RETRYABLE_STATUS_CODES and attempt == 0:
                        last_error = f"GEMINI_HTTP_{response.status_code}: {response.text[:100]}"
                        logger.warning("Transient Gemini error (%s). Retrying in %.1fs (attempt 1/1)...", last_error, RETRY_BACKOFF_SECONDS)
                        await asyncio.sleep(RETRY_BACKOFF_SECONDS)
                        continue
                    else:
                        if response.status_code == 404:
                            last_error = f"Configured Gemini model '{model_name}' is unavailable or not found. Please update model configuration."
                        elif response.status_code in [400, 401, 403]:
                            last_error = f"Gemini API authentication failed (HTTP {response.status_code}): Invalid or unauthorized GEMINI_API_KEY."
                            _invalid_auth_cache["gemini"] = time.time() + 60.0
                        else:
                            last_error = f"GEMINI_HTTP_{response.status_code}: {response.text[:100]}"
                        break

            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as net_err:
                last_error = f"GEMINI_NETWORK_ERROR: {str(net_err)[:100]}"
                if attempt == 0:
                    logger.warning("Transient network error (%s). Retrying in %.1fs (attempt 1/1)...", last_error, RETRY_BACKOFF_SECONDS)
                    await asyncio.sleep(RETRY_BACKOFF_SECONDS)
                    continue
                break
            except Exception as e:
                last_error = f"GEMINI_EXCEPTION: {str(e)[:100]}"
                break

        return {}, last_error, None

    def get_active_provider(self, selected_model: Optional[str] = None) -> Tuple[str, str, str, str]:
        """Returns the active provider configuration tuple: (provider, model_name, api_key, base_url)."""
        return resolve_model(selected_model)

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "You are an expert CRM AI sales intelligence assistant.",
        temperature: float = 0.2,
        selected_model: Optional[str] = None,
        allow_fallback: bool = False
    ) -> Tuple[Dict[str, Any], str, str, Optional[str], Optional[float]]:
        """
        Executes LLM request respecting the selected model/provider.
        Returns: (parsed_dict, analysis_mode, model, fallback_reason, raw_confidence)
        
        Strict error policy: If a specific provider is requested and fails, raises RuntimeError
        unless allow_fallback is explicitly set to True.
        """
        provider, model_name, api_key, base_url = self.get_active_provider(selected_model)

        if provider == "heuristic":
            logger.info("Heuristic engine selected or configured. Running rule-based deterministic analysis.")
            return (
                {},
                "heuristic",
                "crm-deterministic-engine",
                "HEURISTIC_MODE_SELECTED",
                None
            )

        # Circuit breaker check for invalid auth
        if provider in _invalid_auth_cache:
            if time.time() < _invalid_auth_cache[provider]:
                err = f"{provider.upper()}_AUTH_INVALID: API key was rejected by provider recently"
                if not allow_fallback:
                    raise RuntimeError(err)
                return ({}, "heuristic", "crm-deterministic-engine", err, None)
            else:
                _invalid_auth_cache.pop(provider, None)

        # 1. Gemini execution
        if provider == "gemini":
            if not api_key:
                err = "Gemini API key is not configured. Please configure GEMINI_API_KEY."
                logger.error("[ROUTING_ERROR] %s", err)
                if not allow_fallback:
                    raise RuntimeError(err)
                return ({}, "heuristic", model_name, "GEMINI_API_KEY_NOT_CONFIGURED", None)

            logger.info("Calling Gemini provider with model '%s'...", model_name)
            parsed, error, conf = await self._call_gemini(api_key, base_url, model_name, prompt, system_prompt, temperature)
            if not error and parsed:
                logger.info("Gemini analysis completed successfully with model '%s'", model_name)
                return (parsed, "llm", model_name, None, conf)
            else:
                logger.warning("Gemini execution failed: %s", error)
                if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "auto", "default"]:
                    raise RuntimeError(f"Gemini API request failed: {error}")
                return ({}, "heuristic", model_name, error, None)

        # 2. Local LLM execution
        elif provider == "local":
            logger.info("Calling Local LLM provider at '%s' with model '%s'...", base_url, model_name)
            parsed, error, conf = await self._call_local(api_key, base_url, model_name, prompt, system_prompt, temperature)
            if not error and parsed:
                logger.info("Local LLM analysis completed successfully with model '%s'", model_name)
                return (parsed, "llm", model_name, None, conf)
            else:
                logger.warning("Local LLM execution failed: %s", error)
                if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "auto", "default"]:
                    raise RuntimeError(f"Local LLM request failed: {error}")
                return ({}, "heuristic", model_name, error, None)

        # 3. OpenAI execution
        elif provider == "openai":
            if not api_key:
                err = "OpenAI API key is not configured. Please configure OPENAI_API_KEY."
                logger.error("[ROUTING_ERROR] %s", err)
                if not allow_fallback:
                    raise RuntimeError(err)
                return ({}, "heuristic", model_name, "OPENAI_API_KEY_NOT_CONFIGURED", None)

            logger.info("Calling OpenAI provider with model '%s'...", model_name)
            parsed, error, conf = await self._call_openai(api_key, base_url, model_name, prompt, system_prompt, temperature)
            if not error and parsed:
                logger.info("OpenAI analysis completed successfully with model '%s'", model_name)
                return (parsed, "llm", model_name, None, conf)
            else:
                logger.warning("OpenAI execution failed: %s", error)
                if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "auto", "default"]:
                    raise RuntimeError(f"OpenAI API request failed: {error}")
                return ({}, "heuristic", model_name, error, None)

        # 4. Unknown provider
        err = f"Unsupported or unknown AI provider '{provider}'"
        logger.warning(err)
        if not allow_fallback:
            raise RuntimeError(err)
        return ({}, "heuristic", "crm-deterministic-engine", "UNKNOWN_PROVIDER", None)


ai_client = AIClient()
