"""Voice Activity Detection using Silero VAD.

Detects speech and silence with configurable thresholds.
Emits events on speech onset/offset and silence detection.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import AsyncGenerator, Callable

import numpy as np
import structlog
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
vad_false_positives = Counter(
    "vad_false_positives_total",
    "Total false positive detections",
)
vad_total_detections = Counter(
    "vad_detections_total",
    "Total VAD detections (speech + silence)",
)
vad_processing_time = Histogram(
    "vad_processing_ms",
    "Time to process one audio frame",
)


@dataclass
class VADFrame:
    """Single frame result from VAD."""

    timestamp_ms: float
    is_speech: bool
    confidence: float
    duration_ms: float


@dataclass
class VADEvent:
    """VAD event (speech_start, speech_end, silence_detected)."""

    event_type: str  # "speech_start", "speech_end", "silence_detected"
    timestamp_ms: float
    duration_ms: float = 0.0
    confidence: float = 0.0


class SileroVADProcessor:
    """Silero VAD wrapper for real-time voice activity detection.

    Features:
    - 600ms minimum silence threshold (configurable)
    - 500ms minimum speech duration (rejects phantom barge-in)
    - Tracks speech onset/offset with timestamps
    - Async processing, <20ms per frame target
    - Metrics: false_positive_count, total_detections

    Parameters
    ----------
    sample_rate : int
        Audio sample rate in Hz (typically 16000)
    min_silence_duration_ms : int
        Minimum silence duration to trigger silence_detected event
    min_speech_duration_ms : int
        Minimum speech duration to reject phantom interruptions
    frame_duration_ms : int
        Duration of each audio frame
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        min_silence_duration_ms: int = 600,
        min_speech_duration_ms: int = 500,
        frame_duration_ms: int = 20,
    ):
        self.sample_rate = sample_rate
        self.min_silence_duration_ms = min_silence_duration_ms
        self.min_speech_duration_ms = min_speech_duration_ms
        self.frame_duration_ms = frame_duration_ms

        # Import silero VAD model
        try:
            import torch

            self.torch = torch
            self.model, self.utils = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                force_reload=False,
                onnx=False,
            )
            self.get_speech_timestamps, self.save_audio, (
                self.read_audio,
                self.state_holder,
            ) = self.utils
            logger.info("silero_vad_loaded")
        except Exception as e:
            logger.error("silero_vad_load_failed", error=str(e))
            raise

        self.state = self.state_holder()

        # Speech tracking
        self.in_speech = False
        self.speech_start_ms = 0.0
        self.silence_start_ms = 0.0
        self.false_positive_count = 0
        self.total_detections = 0

        # Audio buffer for batch processing
        self.audio_buffer = np.array([], dtype=np.float32)
        self.frame_samples = int(sample_rate * frame_duration_ms / 1000)

        # Callbacks
        self.on_speech_start: list[Callable[[VADEvent], None]] = []
        self.on_speech_end: list[Callable[[VADEvent], None]] = []
        self.on_silence_detected: list[Callable[[VADEvent], None]] = []

    async def process_frame(self, audio_chunk: bytes) -> VADFrame | None:
        """Process a single audio frame asynchronously.

        Parameters
        ----------
        audio_chunk : bytes
            Raw audio bytes (PCM 16-bit)

        Returns
        -------
        VADFrame | None
            VAD frame result, or None if frame is too small
        """
        import time

        start_time = time.time()

        # Convert bytes to numpy float32
        audio_data = np.frombuffer(audio_chunk, dtype=np.int16).astype(np.float32) / 32768.0

        if len(audio_data) < self.frame_samples:
            return None

        # Run VAD in executor to avoid blocking
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._run_vad,
            audio_data[: self.frame_samples],
        )

        elapsed_ms = (time.time() - start_time) * 1000
        vad_processing_time.observe(elapsed_ms)

        return result

    def _run_vad(self, audio_data: np.ndarray) -> VADFrame:
        """Run VAD on audio data (called in executor).

        Parameters
        ----------
        audio_data : np.ndarray
            Audio samples as float32 normalized to [-1, 1]

        Returns
        -------
        VADFrame
            VAD result for this frame
        """
        import time

        timestamp_ms = time.time() * 1000

        # Convert to torch tensor
        audio_tensor = self.torch.tensor(audio_data, dtype=self.torch.float32)

        # Get speech probability (0.0-1.0)
        speech_prob = self.model(audio_tensor, self.sample_rate, self.state).item()

        # Threshold at 0.5
        is_speech = speech_prob > 0.5
        self.total_detections += 1
        vad_total_detections.inc()

        frame = VADFrame(
            timestamp_ms=timestamp_ms,
            is_speech=is_speech,
            confidence=speech_prob,
            duration_ms=self.frame_duration_ms,
        )

        # Handle state transitions
        self._handle_state_transition(frame)

        return frame

    def _handle_state_transition(self, frame: VADFrame) -> None:
        """Handle speech/silence state transitions.

        Parameters
        ----------
        frame : VADFrame
            Current frame result
        """
        import time

        current_time_ms = time.time() * 1000

        if frame.is_speech and not self.in_speech:
            # Speech start
            self.in_speech = True
            self.speech_start_ms = frame.timestamp_ms
            self.silence_start_ms = 0.0
            event = VADEvent(
                event_type="speech_start",
                timestamp_ms=frame.timestamp_ms,
                confidence=frame.confidence,
            )
            for callback in self.on_speech_start:
                callback(event)
            logger.debug(
                "vad_speech_start",
                timestamp_ms=frame.timestamp_ms,
                confidence=frame.confidence,
            )

        elif not frame.is_speech and self.in_speech:
            # Silence detected while in speech
            speech_duration_ms = current_time_ms - self.speech_start_ms
            if speech_duration_ms >= self.min_speech_duration_ms:
                # Valid speech end
                self.in_speech = False
                self.silence_start_ms = frame.timestamp_ms
                event = VADEvent(
                    event_type="speech_end",
                    timestamp_ms=frame.timestamp_ms,
                    duration_ms=speech_duration_ms,
                    confidence=frame.confidence,
                )
                for callback in self.on_speech_end:
                    callback(event)
                logger.debug(
                    "vad_speech_end",
                    duration_ms=speech_duration_ms,
                    confidence=frame.confidence,
                )
            else:
                # Too short, likely phantom — reject
                self.false_positive_count += 1
                vad_false_positives.inc()
                logger.debug(
                    "vad_phantom_rejection",
                    duration_ms=speech_duration_ms,
                    min_required_ms=self.min_speech_duration_ms,
                )

        elif not frame.is_speech and not self.in_speech and self.silence_start_ms > 0:
            # Track silence duration
            silence_duration_ms = current_time_ms - self.silence_start_ms
            if silence_duration_ms >= self.min_silence_duration_ms:
                event = VADEvent(
                    event_type="silence_detected",
                    timestamp_ms=frame.timestamp_ms,
                    duration_ms=silence_duration_ms,
                )
                for callback in self.on_silence_detected:
                    callback(event)
                logger.debug(
                    "vad_silence_detected",
                    duration_ms=silence_duration_ms,
                )
                self.silence_start_ms = 0.0

    async def process_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
    ) -> AsyncGenerator[VADFrame, None]:
        """Process audio stream and emit VAD frames.

        Parameters
        ----------
        audio_stream : AsyncGenerator[bytes, None]
            Stream of audio chunks (PCM 16-bit)

        Yields
        ------
        VADFrame
            VAD result for each frame
        """
        async for chunk in audio_stream:
            frame = await self.process_frame(chunk)
            if frame:
                yield frame

    def subscribe_speech_start(self, callback: Callable[[VADEvent], None]) -> None:
        """Subscribe to speech_start events."""
        self.on_speech_start.append(callback)

    def subscribe_speech_end(self, callback: Callable[[VADEvent], None]) -> None:
        """Subscribe to speech_end events."""
        self.on_speech_end.append(callback)

    def subscribe_silence_detected(self, callback: Callable[[VADEvent], None]) -> None:
        """Subscribe to silence_detected events."""
        self.on_silence_detected.append(callback)

    def reset(self) -> None:
        """Reset VAD state."""
        self.in_speech = False
        self.speech_start_ms = 0.0
        self.silence_start_ms = 0.0
        self.audio_buffer = np.array([], dtype=np.float32)
        self.state = self.state_holder()
        logger.debug("vad_reset")

    def get_metrics(self) -> dict:
        """Get VAD metrics."""
        return {
            "false_positive_count": self.false_positive_count,
            "total_detections": self.total_detections,
            "false_positive_rate": (
                self.false_positive_count / max(self.total_detections, 1)
            ),
        }
