"""Filler phrase injector for backend delays."""

import asyncio
import time
from dataclasses import dataclass
from typing import AsyncGenerator

import structlog
from prometheus_client import Counter

logger = structlog.get_logger()

# Metrics
filler_injected = Counter(
    "filler_injected_total",
    "Total filler phrases injected",
    ["language"],
)


@dataclass
class FillerPhrase:
    """Filler phrase with pre-synthesized audio."""

    text: str
    language: str
    audio_bytes: bytes
    duration_ms: float


class FillerInjector:
    """Inject filler phrases when backend delays exceed threshold.

    Features:
    - Pre-synthesized audio clips (loaded at startup)
    - Default fillers (Hindi): "Ek second dijiye", "Main check karti hoon", "Bilkul"
    - Default fillers (English): "One moment please", "Let me check that for you"
    - Inject when backend delay exceeds 500ms
    - Round-robin selection to avoid repetition
    - Zero TTS latency (pre-cached)

    Parameters
    ----------
    delay_threshold_ms : int
        Delay threshold to trigger filler injection
    """

    def __init__(self, delay_threshold_ms: int = 500):
        self.delay_threshold_ms = delay_threshold_ms

        # Pre-synthesized fillers (placeholder - would be loaded from MinIO/disk)
        self.fillers_by_language: dict[str, list[FillerPhrase]] = {
            "hi": [
                FillerPhrase(
                    text="Ek second dijiye",
                    language="hi",
                    audio_bytes=b"",  # Would be pre-synthesized
                    duration_ms=800,
                ),
                FillerPhrase(
                    text="Main check karti hoon",
                    language="hi",
                    audio_bytes=b"",
                    duration_ms=1200,
                ),
                FillerPhrase(
                    text="Bilkul",
                    language="hi",
                    audio_bytes=b"",
                    duration_ms=600,
                ),
            ],
            "en": [
                FillerPhrase(
                    text="One moment please",
                    language="en",
                    audio_bytes=b"",
                    duration_ms=900,
                ),
                FillerPhrase(
                    text="Let me check that for you",
                    language="en",
                    audio_bytes=b"",
                    duration_ms=1400,
                ),
                FillerPhrase(
                    text="Just a second",
                    language="en",
                    audio_bytes=b"",
                    duration_ms=700,
                ),
            ],
        }

        # Round-robin indices
        self.filler_indices: dict[str, int] = {lang: 0 for lang in self.fillers_by_language}

    async def load_filler_audio(self, minio_client=None) -> None:
        """Load pre-synthesized filler audio from MinIO or storage.

        Parameters
        ----------
        minio_client : object, optional
            MinIO client to fetch audio files
        """
        # In production, would load from:
        # - minio_client.fget_object("vaya-fillers", f"fillers/{lang}/{text}.wav")
        # - or load from pre-generated audio directory
        logger.info("filler_audio_loaded", languages=list(self.fillers_by_language.keys()))

    def get_next_filler(self, language: str) -> FillerPhrase | None:
        """Get next filler phrase in round-robin order.

        Parameters
        ----------
        language : str
            Language code (e.g., "en", "hi")

        Returns
        -------
        FillerPhrase | None
            Next filler, or None if not available
        """
        if language not in self.fillers_by_language:
            language = "en"

        fillers = self.fillers_by_language.get(language, [])
        if not fillers:
            return None

        idx = self.filler_indices.get(language, 0)
        filler = fillers[idx % len(fillers)]

        # Advance round-robin
        self.filler_indices[language] = (idx + 1) % len(fillers)

        return filler

    async def should_inject_filler(
        self,
        elapsed_ms: float,
    ) -> bool:
        """Check if filler should be injected based on delay.

        Parameters
        ----------
        elapsed_ms : float
            Elapsed time since operation started (ms)

        Returns
        -------
        bool
            True if delay exceeds threshold
        """
        return elapsed_ms > self.delay_threshold_ms

    async def inject_filler_stream(
        self,
        language: str,
    ) -> AsyncGenerator[bytes, None]:
        """Stream filler audio.

        Parameters
        ----------
        language : str
            Language code

        Yields
        ------
        bytes
            Audio chunks
        """
        filler = self.get_next_filler(language)
        if not filler or not filler.audio_bytes:
            logger.debug("no_filler_available", language=language)
            return

        filler_injected.labels(language=language).inc()

        # Stream in chunks
        chunk_size = 2048
        for i in range(0, len(filler.audio_bytes), chunk_size):
            chunk = filler.audio_bytes[i : i + chunk_size]
            yield chunk
            # Simulate streaming delay
            await asyncio.sleep(0.01)

        logger.debug(
            "filler_injected",
            language=language,
            text=filler.text,
            duration_ms=filler.duration_ms,
        )

    async def register_custom_filler(
        self,
        language: str,
        text: str,
        audio_bytes: bytes,
        duration_ms: float,
    ) -> None:
        """Register a custom filler phrase.

        Parameters
        ----------
        language : str
            Language code
        text : str
            Filler text
        audio_bytes : bytes
            Pre-synthesized audio
        duration_ms : float
            Duration in milliseconds
        """
        if language not in self.fillers_by_language:
            self.fillers_by_language[language] = []
            self.filler_indices[language] = 0

        filler = FillerPhrase(
            text=text,
            language=language,
            audio_bytes=audio_bytes,
            duration_ms=duration_ms,
        )
        self.fillers_by_language[language].append(filler)
        logger.info(
            "custom_filler_registered",
            language=language,
            text=text,
        )

    def get_metrics(self) -> dict:
        """Get filler metrics."""
        return {
            "fillers_available": {
                lang: len(fillers) for lang, fillers in self.fillers_by_language.items()
            },
        }
