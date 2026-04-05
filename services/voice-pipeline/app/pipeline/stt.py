"""Streaming Speech-to-Text providers.

Supports Deepgram and Sarvam STT with language detection and vocabulary boosting.
"""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncGenerator, Literal

import httpx
import structlog
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
stt_transcriptions = Counter(
    "stt_transcriptions_total",
    "Total transcriptions completed",
    ["provider"],
)
stt_latency = Histogram(
    "stt_latency_ms",
    "Transcription latency",
    ["provider"],
)
stt_wer = Histogram(
    "stt_word_error_rate",
    "Word error rate (if reference available)",
    ["provider"],
)


@dataclass
class STTTranscript:
    """Speech-to-text transcript result."""

    text: str
    language: str
    confidence: float
    is_final: bool
    timestamp_ms: float
    duration_ms: float = 0.0
    provider: str = ""


class STTProvider(ABC):
    """Abstract base class for STT providers."""

    @abstractmethod
    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        language: str | None = None,
        vocabulary: list[str] | None = None,
    ) -> AsyncGenerator[STTTranscript, None]:
        """Transcribe audio stream.

        Parameters
        ----------
        audio_stream : AsyncGenerator[bytes, None]
            Stream of audio chunks (PCM 16-bit, 16kHz)
        language : str | None
            Language code (e.g., "en", "hi")
        vocabulary : list[str] | None
            Custom vocabulary for boosting

        Yields
        ------
        STTTranscript
            Partial and final transcripts
        """
        pass

    @abstractmethod
    async def detect_language(
        self,
        audio_sample: bytes,
    ) -> str:
        """Detect language from audio sample.

        Parameters
        ----------
        audio_sample : bytes
            Audio sample (3-5 seconds)

        Returns
        -------
        str
            Detected language code
        """
        pass


class DeepgramSTTProvider(STTProvider):
    """Deepgram STT provider with WebSocket streaming.

    Features:
    - WebSocket streaming for low latency
    - Partial and final transcripts
    - Custom vocabulary boosting
    - Language detection

    Parameters
    ----------
    api_key : str
        Deepgram API key
    model : str
        Deepgram model identifier
    """

    def __init__(self, api_key: str, model: str = "nova-2"):
        self.api_key = api_key
        self.model = model
        self.base_url = "wss://api.deepgram.com/v1/listen"

    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        language: str | None = None,
        vocabulary: list[str] | None = None,
    ) -> AsyncGenerator[STTTranscript, None]:
        """Stream transcription via Deepgram WebSocket.

        Parameters
        ----------
        audio_stream : AsyncGenerator[bytes, None]
            Audio stream
        language : str | None
            Language code
        vocabulary : list[str] | None
            Custom vocabulary

        Yields
        ------
        STTTranscript
            Transcripts as they arrive
        """
        import time
        import websockets
        import json

        start_time = time.time()
        transcript_count = 0

        # Build query parameters
        params = {
            "model": self.model,
            "encoding": "linear16",
            "sample_rate": "16000",
            "language": language or "en",
        }

        if vocabulary:
            params["keywords"] = ",".join(vocabulary)

        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"{self.base_url}?{query_string}"

        headers = {"Authorization": f"Token {self.api_key}"}

        try:
            async with websockets.connect(url, subprotocols=["json"], extra_headers=headers) as ws:
                # Send audio in a task
                async def send_audio():
                    try:
                        async for chunk in audio_stream:
                            await ws.send(chunk)
                        await ws.send(json.dumps({"type": "CloseStream"}))
                    except Exception as e:
                        logger.error("deepgram_send_failed", error=str(e))

                send_task = asyncio.create_task(send_audio())

                # Receive transcripts
                async for message in ws:
                    try:
                        data = json.loads(message)

                        if data.get("type") == "Results":
                            results = data.get("channel", {}).get("alternatives", [])
                            if results:
                                transcript = results[0].get("transcript", "")
                                is_final = not data.get("is_interim", True)

                                if transcript:
                                    transcript_count += 1
                                    elapsed_ms = (time.time() - start_time) * 1000
                                    stt_latency.labels(provider="deepgram").observe(elapsed_ms)

                                    yield STTTranscript(
                                        text=transcript,
                                        language=language or "en",
                                        confidence=results[0].get("confidence", 0.0),
                                        is_final=is_final,
                                        timestamp_ms=time.time() * 1000,
                                        provider="deepgram",
                                    )

                                    if is_final:
                                        stt_transcriptions.labels(provider="deepgram").inc()

                    except json.JSONDecodeError:
                        logger.debug("deepgram_non_json_message")

                await send_task

        except Exception as e:
            logger.error("deepgram_transcribe_failed", error=str(e))
            raise

    async def detect_language(self, audio_sample: bytes) -> str:
        """Detect language using Deepgram API.

        Parameters
        ----------
        audio_sample : bytes
            Audio sample

        Returns
        -------
        str
            Detected language code
        """
        import json
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.deepgram.com/v1/listen",
                    headers={"Authorization": f"Token {self.api_key}"},
                    params={
                        "model": self.model,
                        "encoding": "linear16",
                        "sample_rate": "16000",
                        "detect_language": "true",
                    },
                    content=audio_sample,
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()
                language = data.get("metadata", {}).get("detected_language", "en")
                logger.info("deepgram_language_detected", language=language)
                return language
        except Exception as e:
            logger.error("deepgram_language_detection_failed", error=str(e))
            return "en"


class SarvamSTTProvider(STTProvider):
    """Sarvam STT provider for Hindi/Indic languages.

    Features:
    - Hindi and Indic language support
    - Code-switching support
    - DPDP compliant (India-based)

    Parameters
    ----------
    api_key : str
        Sarvam API key
    """

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.sarvam.ai/speech-to-text"
        self.supported_languages = ["hi", "ta", "te", "kn", "ml", "en"]

    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        language: str | None = None,
        vocabulary: list[str] | None = None,
    ) -> AsyncGenerator[STTTranscript, None]:
        """Stream transcription via Sarvam API.

        Parameters
        ----------
        audio_stream : AsyncGenerator[bytes, None]
            Audio stream
        language : str | None
            Language code
        vocabulary : list[str] | None
            Custom vocabulary (not supported by Sarvam yet)

        Yields
        ------
        STTTranscript
            Transcripts
        """
        import time
        import json

        # Sarvam doesn't support streaming yet, so collect audio
        audio_data = b""
        async for chunk in audio_stream:
            audio_data += chunk

        if not audio_data:
            return

        start_time = time.time()
        language = language or "hi"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.base_url,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "audio/wav",
                    },
                    params={"language": language},
                    content=audio_data,
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()

                transcript = data.get("transcript", "")
                if transcript:
                    elapsed_ms = (time.time() - start_time) * 1000
                    stt_latency.labels(provider="sarvam").observe(elapsed_ms)
                    stt_transcriptions.labels(provider="sarvam").inc()

                    yield STTTranscript(
                        text=transcript,
                        language=language,
                        confidence=data.get("confidence", 0.8),
                        is_final=True,
                        timestamp_ms=time.time() * 1000,
                        provider="sarvam",
                    )

        except Exception as e:
            logger.error("sarvam_transcribe_failed", error=str(e))
            raise

    async def detect_language(self, audio_sample: bytes) -> str:
        """Detect language from audio.

        Parameters
        ----------
        audio_sample : bytes
            Audio sample

        Returns
        -------
        str
            Detected language code
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.sarvam.ai/language-identification",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    content=audio_sample,
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()
                language = data.get("language", "hi")
                logger.info("sarvam_language_detected", language=language)
                return language
        except Exception as e:
            logger.error("sarvam_language_detection_failed", error=str(e))
            return "hi"


class STTRouter:
    """Route STT requests to appropriate provider based on config.

    Parameters
    ----------
    deepgram_key : str | None
        Deepgram API key
    sarvam_key : str | None
        Sarvam API key
    """

    def __init__(
        self,
        deepgram_key: str | None = None,
        sarvam_key: str | None = None,
    ):
        self.deepgram: DeepgramSTTProvider | None = (
            DeepgramSTTProvider(deepgram_key) if deepgram_key else None
        )
        self.sarvam: SarvamSTTProvider | None = (
            SarvamSTTProvider(sarvam_key) if sarvam_key else None
        )

    async def select_provider(
        self,
        language: str | None = None,
        compliance_mode: Literal["hipaa", "dpdp", "standard"] = "standard",
    ) -> STTProvider:
        """Select best STT provider for language and compliance.

        Parameters
        ----------
        language : str | None
            Language code
        compliance_mode : Literal["hipaa", "dpdp", "standard"]
            Compliance mode

        Returns
        -------
        STTProvider
            Selected provider
        """
        language = language or "en"

        # India compliance requires Sarvam
        if compliance_mode == "dpdp" and language in ["hi", "ta", "te", "kn", "ml"]:
            if self.sarvam:
                return self.sarvam
            if self.deepgram:
                return self.deepgram
            raise ValueError("No STT provider available")

        # Default to Deepgram for English, fallback to Sarvam
        if self.deepgram:
            return self.deepgram
        if self.sarvam:
            return self.sarvam

        raise ValueError("No STT provider available")
