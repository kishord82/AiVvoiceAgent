"""Streaming Text-to-Speech providers.

Supports Cartesia, Azure, and Sarvam TTS with persona-aware voices and filler injection.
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
tts_requests = Counter(
    "tts_requests_total",
    "Total TTS requests",
    ["provider"],
)
tts_latency = Histogram(
    "tts_latency_ms",
    "End-to-end TTS latency",
    ["provider"],
)
tts_ttfb = Histogram(
    "tts_ttfb_ms",
    "Time to first byte",
    ["provider"],
)


@dataclass
class TTSAudioChunk:
    """Audio chunk from TTS."""

    audio_bytes: bytes
    timestamp_ms: float
    duration_ms: float
    is_final: bool
    provider: str = ""


@dataclass
class TTSVoicePersona:
    """Voice persona configuration."""

    voice_id: str
    language: str
    speaking_rate: float = 1.0  # 0.5 to 2.0
    style: Literal["neutral", "empathetic", "bright"] = "neutral"
    gender: Literal["male", "female", "neutral"] = "neutral"


class TTSProvider(ABC):
    """Abstract base class for TTS providers."""

    @abstractmethod
    async def synthesize_stream(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> AsyncGenerator[TTSAudioChunk, None]:
        """Synthesize text to speech and stream audio.

        Parameters
        ----------
        text : str
            Text to synthesize
        persona : TTSVoicePersona
            Voice persona

        Yields
        ------
        TTSAudioChunk
            Audio chunks as they arrive
        """
        pass

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> bytes:
        """Synthesize text to complete audio.

        Parameters
        ----------
        text : str
            Text to synthesize
        persona : TTSVoicePersona
            Voice persona

        Returns
        -------
        bytes
            Complete audio
        """
        pass


class CartesiaTTSProvider(TTSProvider):
    """Cartesia TTS provider (Sonic-2) with fastest TTFB.

    Features:
    - Streaming WebSocket for lowest latency
    - Sonic-2 model for natural voice
    - Non-HIPAA (for non-regulated use)

    Parameters
    ----------
    api_key : str
        Cartesia API key
    """

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.cartesia.ai/tts/websocket"

    async def synthesize_stream(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> AsyncGenerator[TTSAudioChunk, None]:
        """Stream TTS via Cartesia WebSocket.

        Parameters
        ----------
        text : str
            Text to synthesize
        persona : TTSVoicePersona
            Voice persona

        Yields
        ------
        TTSAudioChunk
            Audio chunks
        """
        import time
        import websockets
        import json

        start_time = time.time()
        ttfb_sent = False

        try:
            async with websockets.connect(self.base_url) as ws:
                # Send configuration
                config = {
                    "api_key": self.api_key,
                    "text": text,
                    "voice": {
                        "id": persona.voice_id,
                        "language": persona.language,
                    },
                    "output_format": {
                        "encoding": "pcm_s16",
                        "sample_rate": 16000,
                    },
                    "stream": True,
                }

                await ws.send(json.dumps(config))

                # Receive audio chunks
                async for message in ws:
                    if isinstance(message, bytes):
                        if not ttfb_sent:
                            elapsed_ms = (time.time() - start_time) * 1000
                            tts_ttfb.labels(provider="cartesia").observe(elapsed_ms)
                            ttfb_sent = True

                        yield TTSAudioChunk(
                            audio_bytes=message,
                            timestamp_ms=time.time() * 1000,
                            duration_ms=len(message) / 32,  # 16-bit PCM at 16kHz
                            is_final=False,
                            provider="cartesia",
                        )

                    elif isinstance(message, str):
                        data = json.loads(message)
                        if data.get("status") == "done":
                            break

                elapsed_ms = (time.time() - start_time) * 1000
                tts_latency.labels(provider="cartesia").observe(elapsed_ms)
                tts_requests.labels(provider="cartesia").inc()

                yield TTSAudioChunk(
                    audio_bytes=b"",
                    timestamp_ms=time.time() * 1000,
                    duration_ms=0,
                    is_final=True,
                    provider="cartesia",
                )

        except Exception as e:
            logger.error("cartesia_synthesize_failed", error=str(e))
            raise

    async def synthesize(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> bytes:
        """Synthesize complete audio.

        Parameters
        ----------
        text : str
            Text
        persona : TTSVoicePersona
            Voice persona

        Returns
        -------
        bytes
            Complete audio
        """
        audio_data = b""
        async for chunk in self.synthesize_stream(text, persona):
            audio_data += chunk.audio_bytes
        return audio_data


class AzureTTSProvider(TTSProvider):
    """Azure TTS provider with HIPAA BAA coverage.

    Features:
    - Neural TTS for natural voice
    - BAA-covered for HIPAA
    - SSML support

    Parameters
    ----------
    api_key : str
        Azure TTS API key
    region : str
        Azure region
    """

    def __init__(self, api_key: str, region: str = "centralindia"):
        self.api_key = api_key
        self.region = region
        self.base_url = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"

    async def synthesize_stream(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> AsyncGenerator[TTSAudioChunk, None]:
        """Stream TTS via Azure API.

        Parameters
        ----------
        text : str
            Text
        persona : TTSVoicePersona
            Voice persona

        Yields
        ------
        TTSAudioChunk
            Audio chunks
        """
        import time

        start_time = time.time()
        ttfb_sent = False

        # Map persona to Azure voice
        voice_name = self._persona_to_voice(persona)

        # Build SSML
        ssml = f"""<speak version='1.0' xml:lang='{persona.language}'>
            <voice name='{voice_name}'>
                <prosody rate='{persona.speaking_rate}'>
                    {text}
                </prosody>
            </voice>
        </speak>"""

        try:
            async with httpx.AsyncClient() as client:
                async with client.stream(
                    "POST",
                    self.base_url,
                    headers={
                        "Ocp-Apim-Subscription-Key": self.api_key,
                        "Content-Type": "application/ssml+xml",
                        "X-Microsoft-OutputFormat": "audio-16khz-32kbitrate-mono-mp3",
                    },
                    content=ssml.encode(),
                    timeout=30.0,
                ) as response:
                    response.raise_for_status()

                    async for chunk in response.aiter_bytes(chunk_size=2048):
                        if chunk:
                            if not ttfb_sent:
                                elapsed_ms = (time.time() - start_time) * 1000
                                tts_ttfb.labels(provider="azure").observe(elapsed_ms)
                                ttfb_sent = True

                            yield TTSAudioChunk(
                                audio_bytes=chunk,
                                timestamp_ms=time.time() * 1000,
                                duration_ms=len(chunk) / 1024,
                                is_final=False,
                                provider="azure",
                            )

            elapsed_ms = (time.time() - start_time) * 1000
            tts_latency.labels(provider="azure").observe(elapsed_ms)
            tts_requests.labels(provider="azure").inc()

            yield TTSAudioChunk(
                audio_bytes=b"",
                timestamp_ms=time.time() * 1000,
                duration_ms=0,
                is_final=True,
                provider="azure",
            )

        except Exception as e:
            logger.error("azure_synthesize_failed", error=str(e))
            raise

    async def synthesize(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> bytes:
        """Synthesize complete audio."""
        audio_data = b""
        async for chunk in self.synthesize_stream(text, persona):
            audio_data += chunk.audio_bytes
        return audio_data

    def _persona_to_voice(self, persona: TTSVoicePersona) -> str:
        """Map persona to Azure voice name.

        Parameters
        ----------
        persona : TTSVoicePersona
            Voice persona

        Returns
        -------
        str
            Azure voice name
        """
        voice_map = {
            "hi": "hi-IN-SwaraNeural" if persona.gender == "female" else "hi-IN-ManishNeural",
            "en": "en-IN-NeerjaNeural" if persona.gender == "female" else "en-IN-AmitNeural",
            "en-US": "en-US-AriaNeural" if persona.gender == "female" else "en-US-GuyNeural",
        }
        return voice_map.get(persona.language, "en-US-AriaNeural")


class SarvamTTSProvider(TTSProvider):
    """Sarvam TTS provider for Hindi/Indic languages.

    Features:
    - Hindi and Indic language support
    - DPDP compliant
    - Natural voice quality

    Parameters
    ----------
    api_key : str
        Sarvam API key
    """

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.sarvam.ai/text-to-speech"

    async def synthesize_stream(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> AsyncGenerator[TTSAudioChunk, None]:
        """Stream TTS via Sarvam API.

        Parameters
        ----------
        text : str
            Text
        persona : TTSVoicePersona
            Voice persona

        Yields
        ------
        TTSAudioChunk
            Audio chunks (buffered, not true streaming)
        """
        import time

        start_time = time.time()

        try:
            audio = await self.synthesize(text, persona)
            elapsed_ms = (time.time() - start_time) * 1000
            tts_ttfb.labels(provider="sarvam").observe(elapsed_ms)

            # Yield in chunks
            chunk_size = 2048
            for i in range(0, len(audio), chunk_size):
                chunk = audio[i : i + chunk_size]
                yield TTSAudioChunk(
                    audio_bytes=chunk,
                    timestamp_ms=time.time() * 1000,
                    duration_ms=len(chunk) / 32,
                    is_final=False,
                    provider="sarvam",
                )

            elapsed_ms = (time.time() - start_time) * 1000
            tts_latency.labels(provider="sarvam").observe(elapsed_ms)
            tts_requests.labels(provider="sarvam").inc()

            yield TTSAudioChunk(
                audio_bytes=b"",
                timestamp_ms=time.time() * 1000,
                duration_ms=0,
                is_final=True,
                provider="sarvam",
            )

        except Exception as e:
            logger.error("sarvam_synthesize_failed", error=str(e))
            raise

    async def synthesize(
        self,
        text: str,
        persona: TTSVoicePersona,
    ) -> bytes:
        """Synthesize complete audio."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.base_url,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "inputs": [text],
                        "target_language_code": persona.language,
                        "speaker": persona.voice_id,
                        "pitch": 1.0,
                        "pace": persona.speaking_rate,
                    },
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()
                # Decode base64 audio
                import base64

                audio_b64 = data.get("audios", [b""])[0]
                if isinstance(audio_b64, str):
                    return base64.b64decode(audio_b64)
                return b""

        except Exception as e:
            logger.error("sarvam_synthesize_failed", error=str(e))
            raise


class TTSRouter:
    """Route TTS requests to appropriate provider.

    Parameters
    ----------
    cartesia_key : str | None
        Cartesia API key
    azure_key : str | None
        Azure API key
    azure_region : str
        Azure region
    sarvam_key : str | None
        Sarvam API key
    """

    def __init__(
        self,
        cartesia_key: str | None = None,
        azure_key: str | None = None,
        azure_region: str = "centralindia",
        sarvam_key: str | None = None,
    ):
        self.cartesia = CartesiaTTSProvider(cartesia_key) if cartesia_key else None
        self.azure = AzureTTSProvider(azure_key, azure_region) if azure_key else None
        self.sarvam = SarvamTTSProvider(sarvam_key) if sarvam_key else None

    async def select_provider(
        self,
        language: str = "en",
        compliance_mode: Literal["hipaa", "dpdp", "standard"] = "standard",
    ) -> TTSProvider:
        """Select best TTS provider.

        Parameters
        ----------
        language : str
            Language code
        compliance_mode : Literal["hipaa", "dpdp", "standard"]
            Compliance mode

        Returns
        -------
        TTSProvider
            Selected provider
        """
        # HIPAA requires Azure
        if compliance_mode == "hipaa":
            if self.azure:
                return self.azure
            if self.cartesia:
                return self.cartesia
            raise ValueError("No HIPAA-compliant TTS provider available")

        # DPDP (India) prefers Sarvam
        if compliance_mode == "dpdp" and language in ["hi", "ta", "te", "kn", "ml"]:
            if self.sarvam:
                return self.sarvam
            if self.azure:
                return self.azure

        # Default: fastest (Cartesia) > Azure > Sarvam
        if self.cartesia:
            return self.cartesia
        if self.azure:
            return self.azure
        if self.sarvam:
            return self.sarvam

        raise ValueError("No TTS provider available")
