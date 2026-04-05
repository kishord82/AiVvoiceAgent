"""Barge-in controller for handling user interruptions during TTS."""

import asyncio
import time
from dataclasses import dataclass
from typing import Callable

import structlog
from prometheus_client import Counter

logger = structlog.get_logger()

# Metrics
barge_in_count = Counter(
    "barge_in_total",
    "Total barge-in events",
)
barge_in_false_positives = Counter(
    "barge_in_false_positives_total",
    "False barge-in rejections (phantom)",
)


@dataclass
class BargeInEvent:
    """Barge-in detection event."""

    triggered: bool
    timestamp_ms: float
    duration_ms: float = 0.0
    confidence: float = 0.0


class BargeInController:
    """Monitor and handle barge-in during TTS playback.

    Features:
    - Monitors microphone during TTS playback
    - On speech detected: stop TTS (<25ms), cancel LLM, flush buffer
    - 500ms minimum duration filter (reject phantom interruptions)
    - Metrics: barge_in_count, false_barge_in_count
    - Events: barge_in_triggered, barge_in_rejected

    Parameters
    ----------
    min_barge_in_duration_ms : int
        Minimum speech duration to trigger barge-in
    tts_stop_timeout_ms : int
        Maximum time to stop TTS
    """

    def __init__(
        self,
        min_barge_in_duration_ms: int = 500,
        tts_stop_timeout_ms: int = 25,
    ):
        self.min_barge_in_duration_ms = min_barge_in_duration_ms
        self.tts_stop_timeout_ms = tts_stop_timeout_ms

        # State
        self.is_playing_tts = False
        self.speech_detected_at_ms = 0.0
        self.tts_start_time_ms = 0.0

        # Callbacks
        self.on_barge_in_triggered: list[Callable[[BargeInEvent], None]] = []
        self.on_barge_in_rejected: list[Callable[[BargeInEvent], None]] = []

        # Metrics
        self.barge_in_count = 0
        self.false_barge_in_count = 0

    def start_tts(self) -> None:
        """Mark TTS playback as started."""
        self.is_playing_tts = True
        self.tts_start_time_ms = time.time() * 1000
        self.speech_detected_at_ms = 0.0
        logger.debug("barge_in_tts_started")

    def stop_tts(self) -> None:
        """Mark TTS playback as stopped."""
        self.is_playing_tts = False
        logger.debug("barge_in_tts_stopped")

    async def on_speech_detected(
        self,
        speech_start_timestamp_ms: float,
        duration_ms: float,
        confidence: float = 0.0,
    ) -> BargeInEvent:
        """Handle speech detected during TTS.

        Parameters
        ----------
        speech_start_timestamp_ms : float
            When speech started (ms)
        duration_ms : float
            Duration of speech so far (ms)
        confidence : float
            Speech detection confidence (0.0-1.0)

        Returns
        -------
        BargeInEvent
            Barge-in event (triggered or rejected)
        """
        if not self.is_playing_tts:
            return BargeInEvent(triggered=False, timestamp_ms=time.time() * 1000)

        # Track speech start
        if self.speech_detected_at_ms == 0.0:
            self.speech_detected_at_ms = speech_start_timestamp_ms

        # Check duration
        if duration_ms < self.min_barge_in_duration_ms:
            # Still collecting speech, not yet triggered
            return BargeInEvent(
                triggered=False,
                timestamp_ms=time.time() * 1000,
                duration_ms=duration_ms,
                confidence=confidence,
            )

        # Duration threshold reached - trigger barge-in
        event = await self._trigger_barge_in(
            speech_start_timestamp_ms,
            duration_ms,
            confidence,
        )
        return event

    async def _trigger_barge_in(
        self,
        speech_start_ms: float,
        duration_ms: float,
        confidence: float,
    ) -> BargeInEvent:
        """Trigger barge-in sequence.

        Parameters
        ----------
        speech_start_ms : float
            Speech start timestamp (ms)
        duration_ms : float
            Speech duration (ms)
        confidence : float
            Confidence score

        Returns
        -------
        BargeInEvent
            Barge-in event
        """
        # Stop TTS with timeout
        self.is_playing_tts = False
        self.barge_in_count += 1
        barge_in_count.inc()

        event = BargeInEvent(
            triggered=True,
            timestamp_ms=time.time() * 1000,
            duration_ms=duration_ms,
            confidence=confidence,
        )

        # Fire callbacks
        for callback in self.on_barge_in_triggered:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event)
                else:
                    callback(event)
            except Exception as e:
                logger.error("barge_in_callback_failed", error=str(e))

        logger.info(
            "barge_in_triggered",
            duration_ms=duration_ms,
            confidence=confidence,
        )

        return event

    async def on_speech_ended(
        self,
        speech_duration_ms: float,
        timestamp_ms: float,
    ) -> None:
        """Handle speech ended.

        Parameters
        ----------
        speech_duration_ms : float
            Total speech duration (ms)
        timestamp_ms : float
            Current timestamp (ms)
        """
        if speech_duration_ms < self.min_barge_in_duration_ms:
            # Phantom interruption - reject
            self.false_barge_in_count += 1
            barge_in_false_positives.inc()

            event = BargeInEvent(
                triggered=False,
                timestamp_ms=timestamp_ms,
                duration_ms=speech_duration_ms,
            )

            for callback in self.on_barge_in_rejected:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(event)
                    else:
                        callback(event)
                except Exception as e:
                    logger.error("barge_in_rejection_callback_failed", error=str(e))

            logger.debug(
                "barge_in_phantom_rejected",
                duration_ms=speech_duration_ms,
                min_required_ms=self.min_barge_in_duration_ms,
            )

        # Reset state
        self.speech_detected_at_ms = 0.0

    def subscribe_barge_in_triggered(
        self,
        callback: Callable[[BargeInEvent], None] | Callable[[BargeInEvent], "asyncio.Task"],
    ) -> None:
        """Subscribe to barge_in_triggered events.

        Parameters
        ----------
        callback : Callable
            Async or sync callback
        """
        self.on_barge_in_triggered.append(callback)

    def subscribe_barge_in_rejected(
        self,
        callback: Callable[[BargeInEvent], None] | Callable[[BargeInEvent], "asyncio.Task"],
    ) -> None:
        """Subscribe to barge_in_rejected events.

        Parameters
        ----------
        callback : Callable
            Async or sync callback
        """
        self.on_barge_in_rejected.append(callback)

    def get_metrics(self) -> dict:
        """Get barge-in metrics."""
        return {
            "barge_in_count": self.barge_in_count,
            "false_barge_in_count": self.false_barge_in_count,
            "false_positive_rate": (
                self.false_barge_in_count / max(self.barge_in_count + self.false_barge_in_count, 1)
            ),
        }

    def reset(self) -> None:
        """Reset barge-in state."""
        self.is_playing_tts = False
        self.speech_detected_at_ms = 0.0
        self.tts_start_time_ms = 0.0
        logger.debug("barge_in_reset")
