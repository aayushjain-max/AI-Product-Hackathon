import os
import time
import base64
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Tuple
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("nexus.transcription")

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm", ".flac", ".mp4", ".mpeg"}
MAX_AUDIO_SIZE_BYTES = 25 * 1024 * 1024  # 25MB standard limit

AUDIO_MIME_MAP = {
    ".mp3": "audio/mp3",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
    ".mp4": "audio/mp4",
    ".mpeg": "audio/mpeg"
}


class TranscriptionError(Exception):
    """Base error for audio transcription failures."""
    pass


class TranscriptionUnavailableError(TranscriptionError):
    """Raised when transcription service or model is unconfigured/unavailable."""
    pass


class TranscriptionValidationError(TranscriptionError):
    """Raised when audio file format or content is invalid."""
    pass


class TranscriptionResult:
    def __init__(
        self,
        transcript: str,
        language: Optional[str] = "en",
        duration_seconds: Optional[float] = None,
        provider: str = "gemini",
        model: Optional[str] = "gemini-2.5-flash",
        quality: str = "good",
        requires_review: bool = False,
        is_mock: bool = False,
        error: Optional[str] = None
    ):
        self.transcript = transcript
        self.language = language
        self.duration_seconds = duration_seconds
        self.provider = provider
        self.model = model
        self.quality = quality  # "good", "low", "unusable"
        self.requires_review = requires_review
        self.is_mock = is_mock
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transcript": self.transcript,
            "language": self.language,
            "duration_seconds": self.duration_seconds,
            "provider": self.provider,
            "model": self.model,
            "quality": self.quality,
            "requires_review": self.requires_review,
            "is_mock": self.is_mock,
            "error": self.error
        }


def get_audio_duration(file_path: str) -> Optional[float]:
    """
    Extracts true audio recording duration in seconds from the container metadata.
    Returns None if duration cannot be determined (never returns execution latency).
    """
    if not file_path or not os.path.exists(file_path):
        return None

    # Probe 1: mutagen (handles MP3, M4A, MP4, FLAC, OGG, WAV)
    try:
        import mutagen
        audio_file = mutagen.File(file_path)
        if audio_file is not None and audio_file.info and getattr(audio_file.info, "length", None):
            duration = float(audio_file.info.length)
            if duration > 0:
                return duration
    except Exception as e:
        logger.debug("mutagen duration probe skipped for %s: %s", file_path, e)

    # Probe 2: PyAV container inspection
    try:
        import av
        with av.open(file_path) as container:
            if container.duration is not None:
                duration = float(container.duration) / float(av.time_base)
                if duration > 0:
                    return duration
            for stream in container.streams.audio:
                if stream.duration is not None and stream.time_base is not None:
                    duration = float(stream.duration * stream.time_base)
                    if duration > 0:
                        return duration
    except Exception as e:
        logger.debug("av duration probe skipped for %s: %s", file_path, e)

    # Probe 3: standard wave library (for WAV)
    try:
        import wave
        with wave.open(file_path, "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return float(frames) / float(rate)
    except Exception:
        pass

    return None


def assess_transcript_quality(transcript: str) -> Tuple[str, bool]:
    """
    Evaluates transcript text for usability and quality.
    Returns (quality_str, requires_review_bool).
    """
    if not transcript or not transcript.strip():
        return "unusable", True

    clean = transcript.strip()
    if len(clean) < 20:
        return "low", True

    words = clean.split()
    if len(words) >= 6 and len(set(words)) <= 2:
        return "unusable", True

    if ("(no audible speech" in clean.lower() or "inaudible" in clean.lower()) and len(words) < 8:
        return "low", True

    return "good", False


class BaseTranscriber(ABC):
    """Abstract interface for Speech-to-Text providers."""

    @abstractmethod
    async def transcribe(self, file_path: str) -> TranscriptionResult:
        """Transcribes the audio file and returns a TranscriptionResult."""
        pass


class GeminiTranscriber(BaseTranscriber):
    """Google Gemini Multimodal Audio Speech-to-Text provider."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = model or os.getenv("STT_MODEL") or os.getenv("LLM_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"

    async def transcribe(self, file_path: str) -> TranscriptionResult:
        if not self.api_key:
            raise TranscriptionUnavailableError("GEMINI_API_KEY is not configured for Gemini STT.")

        ext = os.path.splitext(file_path)[1].lower()
        mime_type = AUDIO_MIME_MAP.get(ext, "audio/mp4" if ext == ".m4a" else "audio/mp3")

        with open(file_path, "rb") as f:
            audio_bytes = f.read()
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")

        gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "contents": [{
                "parts": [
                    {
                        "text": "Provide an accurate verbatim transcript of this audio recording. Return only the verbatim transcript text without preamble, conversational remarks, or markdown tags."
                    },
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": audio_b64
                        }
                    }
                ]
            }],
            "generationConfig": {
                "temperature": 0.0
            }
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(gemini_url, json=payload)

        if resp.status_code == 200:
            data = resp.json()
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            transcript_text = parts[0].get("text", "").strip() if parts else ""
            quality, req_review = assess_transcript_quality(transcript_text)
            duration = get_audio_duration(file_path)

            return TranscriptionResult(
                transcript=transcript_text,
                language="en",
                duration_seconds=duration,
                provider="gemini",
                model=self.model,
                quality=quality,
                requires_review=req_review,
                is_mock=False
            )
        elif resp.status_code == 404:
            raise TranscriptionUnavailableError("Configured AI/STT model is unavailable. Please update the model configuration.")
        else:
            err_msg = f"Gemini STT API error (HTTP {resp.status_code}): {resp.text[:200]}"
            logger.warning("[STT_WARN] %s", err_msg)
            raise TranscriptionError(err_msg)


class OpenAITranscriber(BaseTranscriber):
    """OpenAI Whisper Speech-to-Text provider."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or os.getenv("TRANSCRIPTION_API_KEY") or ""
        self.model = model or os.getenv("OPENAI_STT_MODEL") or os.getenv("TRANSCRIPTION_MODEL") or "whisper-1"
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL") or os.getenv("TRANSCRIPTION_BASE_URL") or "https://api.openai.com/v1").rstrip("/")

    async def transcribe(self, file_path: str) -> TranscriptionResult:
        if not self.api_key:
            raise TranscriptionUnavailableError("OPENAI_API_KEY is not configured for OpenAI STT.")

        filename = os.path.basename(file_path)
        ext = os.path.splitext(filename)[1].lower()
        mime_type = AUDIO_MIME_MAP.get(ext, "application/octet-stream")
        url = f"{self.base_url}/audio/transcriptions"

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        files = {"file": (filename, file_bytes, mime_type)}
        data = {"model": self.model if self.model == "whisper-1" else "whisper-1", "response_format": "json"}
        headers = {"Authorization": f"Bearer {self.api_key}"}

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, headers=headers, data=data, files=files)

        if response.status_code == 200:
            resp_json = response.json()
            transcript_text = resp_json.get("text", "").strip()
            quality, req_review = assess_transcript_quality(transcript_text)
            duration = float(resp_json.get("duration")) if resp_json.get("duration") else get_audio_duration(file_path)

            return TranscriptionResult(
                transcript=transcript_text,
                language=resp_json.get("language", "en"),
                duration_seconds=duration,
                provider="openai",
                model=self.model,
                quality=quality,
                requires_review=req_review,
                is_mock=False
            )
        elif response.status_code == 404:
            raise TranscriptionUnavailableError("Configured AI/STT model is unavailable. Please update the model configuration.")
        else:
            err_msg = f"OpenAI Whisper API error (HTTP {response.status_code}): {response.text[:200]}"
            logger.warning("[STT_WARN] %s", err_msg)
            raise TranscriptionError(err_msg)


class FasterWhisperTranscriber(BaseTranscriber):
    """Local offline faster-whisper STT provider with CPU fallback."""

    _model_instance = None
    _loaded_model_name = None

    def __init__(self, model_name: Optional[str] = None, device: Optional[str] = None, compute_type: Optional[str] = None):
        self.model_name = model_name or os.getenv("WHISPER_MODEL", "small")
        self.device = device or os.getenv("WHISPER_DEVICE", "cpu")
        self.compute_type = compute_type or os.getenv("WHISPER_COMPUTE_TYPE", "int8")

    @classmethod
    def get_model(cls, model_name: str, device: str, compute_type: str):
        """Lazy-loads and caches the faster-whisper model singleton."""
        if cls._model_instance is None or cls._loaded_model_name != f"{model_name}_{device}_{compute_type}":
            try:
                from faster_whisper import WhisperModel
                logger.info("[FASTER_WHISPER] Loading Whisper model '%s' on %s (%s)...", model_name, device, compute_type)
                cls._model_instance = WhisperModel(
                    model_name,
                    device=device,
                    compute_type=compute_type,
                    cpu_threads=4
                )
                cls._loaded_model_name = f"{model_name}_{device}_{compute_type}"
                logger.info("[FASTER_WHISPER] Whisper model loaded successfully.")
            except Exception as e:
                logger.error("[FASTER_WHISPER] Failed to load WhisperModel: %s", e)
                raise TranscriptionUnavailableError(f"faster-whisper model initialization failed: {e}")
        return cls._model_instance

    async def transcribe(self, file_path: str) -> TranscriptionResult:
        import asyncio
        start_t = time.time()

        def _sync_transcribe():
            model = self.get_model(self.model_name, self.device, self.compute_type)
            segments, info = model.transcribe(file_path, beam_size=5, vad_filter=True)
            text_parts = [segment.text for segment in segments]
            full_text = " ".join(text_parts).strip()
            return full_text, info.language, info.duration

        try:
            loop = asyncio.get_running_loop()
            transcript_text, detected_lang, probed_duration = await loop.run_in_executor(None, _sync_transcribe)
            
            duration = probed_duration or get_audio_duration(file_path)
            quality, req_review = assess_transcript_quality(transcript_text)

            logger.info("[FASTER_WHISPER_COMPLETE] Transcribed in %.2fs (length: %d chars, lang: %s, duration: %ss)",
                        time.time() - start_t, len(transcript_text), detected_lang, duration)

            return TranscriptionResult(
                transcript=transcript_text,
                language=detected_lang or "en",
                duration_seconds=duration,
                provider="faster-whisper",
                model=self.model_name,
                quality=quality,
                requires_review=req_review,
                is_mock=False
            )
        except Exception as e:
            logger.error("[FASTER_WHISPER_FAILED] Error during offline transcription: %s", e)
            raise TranscriptionError(f"faster-whisper transcription failed: {e}")


class MockTranscriber(BaseTranscriber):
    """Simulated transcriber for test environments when TRANSCRIPTION_MODE=mock."""

    async def transcribe(self, file_path: str) -> TranscriptionResult:
        filename = os.path.basename(file_path)
        transcript_text = f"[MOCK TRANSCRIPT for {filename}]: Simulated conversation transcript."
        quality, req_review = assess_transcript_quality(transcript_text)
        return TranscriptionResult(
            transcript=transcript_text,
            language="en",
            duration_seconds=30.0,
            provider="mock",
            model="mock-whisper-engine",
            quality=quality,
            requires_review=req_review,
            is_mock=True
        )


class TranscriptionService:
    """
    Unified Speech-to-Text Transcription Service.
    Architecture:
      1. Explicit Mock check (TRANSCRIPTION_MODE=mock)
      2. Primary STT execution (Gemini / OpenAI / faster-whisper)
      3. Fallback to local faster-whisper on primary failure
      4. Clear exception failure on terminal error (NO FAKE TRANSCRIPTS)
    """

    def __init__(self):
        pass

    def get_config(self, selected_model: Optional[str] = None) -> Dict[str, Any]:
        """
        Dynamically reads configuration so updates to environment variables / model selection are immediately respected.
        """
        explicit_mode = getattr(self, "mode", None)
        mode = explicit_mode if explicit_mode is not None else os.getenv("TRANSCRIPTION_MODE", "real").lower()

        explicit_api_key = getattr(self, "api_key", None)
        openai_key = explicit_api_key if explicit_api_key is not None else (os.getenv("OPENAI_API_KEY") or os.getenv("TRANSCRIPTION_API_KEY", ""))
        gemini_key = os.getenv("GEMINI_API_KEY", "")

        sel = (selected_model or "").lower()
        if sel:
            if "gemini" in sel or "google" in sel:
                provider = "gemini"
            elif any(k in sel for k in ["local", "whisper", "ollama", "llama"]):
                provider = "faster-whisper"
            elif "openai" in sel or "whisper-1" in sel:
                provider = "openai"
            else:
                provider = os.getenv("STT_PROVIDER", "gemini").lower()
        else:
            explicit_provider = getattr(self, "provider", None)
            if explicit_provider:
                provider = explicit_provider.lower()
            else:
                stt_provider_env = os.getenv("STT_PROVIDER")
                if stt_provider_env:
                    provider = stt_provider_env.lower()
                else:
                    provider = os.getenv("AI_PROVIDER", "gemini").lower()

        model = getattr(self, "model", None) or os.getenv("STT_MODEL") or os.getenv("OPENAI_STT_MODEL") or os.getenv("LLM_MODEL") or "gemini-2.5-flash"
        base_url = (getattr(self, "base_url", None) or os.getenv("OPENAI_BASE_URL") or os.getenv("TRANSCRIPTION_BASE_URL") or "https://api.openai.com/v1").rstrip("/")

        return {
            "mode": mode,
            "provider": provider,
            "openai_key": openai_key,
            "gemini_key": gemini_key,
            "model": model,
            "base_url": base_url,
            "explicit_empty_key": explicit_api_key == ""
        }

    def validate_audio_file(self, file_path: str) -> None:
        """Validates that the file exists, is non-empty, and has a supported audio extension."""
        if not file_path or not os.path.exists(file_path):
            raise TranscriptionValidationError(f"Audio file not found at path: {file_path}")

        file_size = os.path.getsize(file_path)
        if file_size == 0:
            raise TranscriptionValidationError(f"Audio file is empty (0 bytes): {file_path}")

        if file_size > MAX_AUDIO_SIZE_BYTES:
            raise TranscriptionValidationError(
                f"Audio file size ({file_size} bytes) exceeds maximum allowable limit of {MAX_AUDIO_SIZE_BYTES} bytes (25MB)"
            )

        ext = os.path.splitext(file_path)[1].lower()
        if ext not in ALLOWED_AUDIO_EXTENSIONS:
            raise TranscriptionValidationError(
                f"Unsupported audio format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}"
            )

    async def transcribe_audio_file(
        self,
        file_path: str,
        allow_fallback: bool = True,
        selected_model: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribes an audio file using real speech-to-text with multi-provider failover.
        Never fabricates fake transcripts.
        """
        self.validate_audio_file(file_path)
        cfg = self.get_config(selected_model=selected_model)
        filename = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)

        logger.info("[STT_STARTED] Transcribing file '%s' (size: %d bytes, provider: %s, model: %s)",
                    filename, file_size, cfg["provider"], cfg["model"])

        # 1. Explicit Mock Mode (test environments only)
        if cfg["mode"] == "mock":
            logger.warning("[DEV ONLY] Mock transcription active for '%s'", filename)
            return await MockTranscriber().transcribe(file_path)

        # 2. Strict test assertion support
        if getattr(self, "api_key", None) == "":
            raise TranscriptionUnavailableError("Transcription unavailable: OPENAI_API_KEY or TRANSCRIPTION_API_KEY is not configured.")

        primary_provider = cfg["provider"]
        last_exception = None

        # 3. Attempt Primary Transcriber
        try:
            if primary_provider == "gemini":
                if not cfg["gemini_key"]:
                    raise TranscriptionUnavailableError("GEMINI_API_KEY is not configured.")
                transcriber = GeminiTranscriber(api_key=cfg["gemini_key"], model=cfg["model"])
                return await transcriber.transcribe(file_path)

            elif primary_provider == "openai":
                if not cfg["openai_key"]:
                    raise TranscriptionUnavailableError("OPENAI_API_KEY is not configured.")
                transcriber = OpenAITranscriber(api_key=cfg["openai_key"], model=cfg["model"], base_url=cfg["base_url"])
                return await transcriber.transcribe(file_path)

            elif primary_provider == "faster-whisper":
                transcriber = FasterWhisperTranscriber()
                return await transcriber.transcribe(file_path)

            else:
                logger.warning("[STT_WARN] Unknown STT provider '%s'", primary_provider)
                raise TranscriptionUnavailableError(f"Unsupported STT provider: {primary_provider}")

        except (TranscriptionUnavailableError, TranscriptionError, Exception) as primary_err:
            last_exception = primary_err
            logger.warning("[STT_PRIMARY_FAILED] Primary STT provider '%s' failed for '%s': %s",
                           primary_provider, filename, primary_err)

        # 4. Attempt Local faster-whisper Fallback (if enabled and primary was not faster-whisper)
        if allow_fallback and primary_provider != "faster-whisper":
            logger.info("[STT_FALLBACK] Attempting local faster-whisper CPU fallback for '%s'...", filename)
            try:
                fallback_transcriber = FasterWhisperTranscriber()
                result = await fallback_transcriber.transcribe(file_path)
                logger.info("[STT_FALLBACK_SUCCESS] faster-whisper fallback succeeded for '%s'", filename)
                return result
            except Exception as fallback_err:
                logger.error("[STT_FALLBACK_FAILED] faster-whisper fallback also failed for '%s': %s",
                             filename, fallback_err)
                last_exception = fallback_err

        # 5. Terminal Failure — Never Fabricate Fake Transcripts!
        error_msg = f"Transcription failed for '{filename}': {last_exception or 'No provider available'}"
        logger.error("[STT_TERMINAL_FAILURE] %s", error_msg)
        if isinstance(last_exception, TranscriptionUnavailableError):
            raise last_exception
        raise TranscriptionError(error_msg)


transcription_service = TranscriptionService()

