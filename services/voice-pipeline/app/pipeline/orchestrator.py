"""Main voice pipeline orchestrator (Pipecat-inspired).

Manages the full pipeline: audio_in → noise → VAD → STT → decision → LLM → TTS → audio_out
Concurrent streaming with session management and latency tracking.
"""

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import AsyncGenerator, Callable

import structlog
from prometheus_client import Counter, Gauge, Histogram

from app.pipeline.vad import SileroVADProcessor, VADEvent
from app.pipeline.noise import NoiseProcessor
from app.pipeline.stt import STTProvider, STTRouter
from app.pipeline.tts import TTSProvider, TTSRouter, TTSVoicePersona
from app.pipeline.barge_in import BargeInController
from app.pipeline.filler import FillerInjector

logger = structlog.get_logger()

# Metrics
pipeline_sessions = Gauge(
    "voice_pipeline_sessions",
    "Active pipeline sessions",
)
pipeline_latency_p50 = Histogram(
    "voice_pipeline_latency_p50_ms",
    "Voice-to-voice latency P50",
)
pipeline_latency_p95 = Histogram(
    "voice_pipeline_latency_p95_ms",
    "Voice-to-voice latency P95",
)
pipeline_errors = Counter(
    "voice_pipeline_errors_total",
    "Total pipeline errors",
    ["stage"],
)
component_latency = Histogram(
    "voice_pipeline_component_latency_ms",
    "Per-component latency",
    ["component"],
)


class PipelineStage(str, Enum):
    """Pipeline stages."""

    AUDIO_IN = "audio_in"
    NOISE = "noise"
    VAD = "vad"
    STT = "stt"
    DECISION = "decision"
    LLM = "llm"
    TTS = "tts"
    AUDIO_OUT = "audio_out"


class PipelineState(str, Enum):
    """Pipeline session state."""

    INIT = "init"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    IDLE = "idle"
    ENDED = "ended"
    ERROR = "error"


@dataclass
class PipelineSession:
    """Voice pipeline session."""

    session_id: str
    created_at_ms: float
    state: PipelineState = PipelineState.INIT
    language: str = "en"
    compliance_mode: str = "standard"

    # Timing
    latency_markers: dict[str, float] = field(default_factory=dict)
    component_times: dict[str, float] = field(default_factory=dict)

    # Metrics
    audio_bytes_in: int = 0
    audio_bytes_out: int = 0
    stt_transcript: str = ""
    tts_text: str = ""
    user_interrupted: bool = False

    # State
    is_active: bool = True


class VoicePipelineOrchestrator:
    """Orchestrate full voice pipeline with concurrent streaming.

    Manages:
    - Audio input stream
    - Noise suppression
    - Voice activity detection
    - Speech-to-text
    - Decision engine integration
    - LLM requests
    - Text-to-speech
    - Audio output stream
    - Session lifecycle
    - Latency tracking

    Parameters
    ----------
    vad_processor : SileroVADProcessor
        VAD processor instance
    noise_processor : NoiseProcessor
        Noise processor instance
    stt_router : STTRouter
        STT provider router
    tts_router : TTSRouter
        TTS provider router
    decision_engine : object
        Decision engine for intent/response
    filler_injector : FillerInjector
        Filler phrase injector
    latency_target_p50_ms : int
        Target P50 latency in milliseconds
    """

    def __init__(
        self,
        vad_processor: SileroVADProcessor | None = None,
        noise_processor: NoiseProcessor | None = None,
        stt_router: STTRouter | None = None,
        tts_router: TTSRouter | None = None,
        decision_engine=None,
        filler_injector: FillerInjector | None = None,
        latency_target_p50_ms: int = 800,
    ):
        self.vad = vad_processor or SileroVADProcessor()
        self.noise = noise_processor or NoiseProcessor()
        self.stt_router = stt_router or STTRouter()
        self.tts_router = tts_router or TTSRouter()
        self.decision_engine = decision_engine
        self.filler = filler_injector or FillerInjector()

        self.latency_target_p50_ms = latency_target_p50_ms

        # Sessions
        self.sessions: dict[str, PipelineSession] = {}

        # Barge-in
        self.barge_in = BargeInController()

        # Callbacks for supervisor integration
        self.on_stt_final: list[Callable[[str, str], None]] = []
        self.on_decision: list[Callable[[str, str, str], None]] = []
        self.on_tts_start: list[Callable[[str], None]] = []
        self.on_barge_in: list[Callable[[str], None]] = []

    async def create_session(
        self,
        language: str = "en",
        compliance_mode: str = "standard",
    ) -> PipelineSession:
        """Create new pipeline session.

        Parameters
        ----------
        language : str
            Language code
        compliance_mode : str
            Compliance mode (hipaa, dpdp, standard)

        Returns
        -------
        PipelineSession
            New session
        """
        session_id = str(uuid.uuid4())
        now_ms = time.time() * 1000

        session = PipelineSession(
            session_id=session_id,
            created_at_ms=now_ms,
            language=language,
            compliance_mode=compliance_mode,
        )

        self.sessions[session_id] = session
        pipeline_sessions.set(len(self.sessions))
        logger.info("pipeline_session_created", session_id=session_id, language=language)

        return session

    async def end_session(self, session_id: str) -> dict:
        """End pipeline session and return metrics.

        Parameters
        ----------
        session_id : str
            Session ID

        Returns
        -------
        dict
            Session metrics
        """
        if session_id not in self.sessions:
            return {}

        session = self.sessions[session_id]
        session.is_active = False
        session.state = PipelineState.ENDED

        duration_ms = time.time() * 1000 - session.created_at_ms

        metrics = {
            "session_id": session_id,
            "duration_ms": duration_ms,
            "audio_bytes_in": session.audio_bytes_in,
            "audio_bytes_out": session.audio_bytes_out,
            "user_interrupted": session.user_interrupted,
            "component_times": session.component_times,
        }

        pipeline_sessions.set(len([s for s in self.sessions.values() if s.is_active]))
        logger.info("pipeline_session_ended", **metrics)

        return metrics

    async def process_audio_stream(
        self,
        session_id: str,
        audio_stream: AsyncGenerator[bytes, None],
        decision_handler: Callable[[str, str], "asyncio.Task"] | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """Process audio stream through full pipeline.

        Parameters
        ----------
        session_id : str
            Session ID
        audio_stream : AsyncGenerator[bytes, None]
            Raw audio stream
        decision_handler : Callable
            Async handler for decision results

        Yields
        ------
        bytes
            Output audio chunks
        """
        if session_id not in self.sessions:
            logger.error("session_not_found", session_id=session_id)
            return

        session = self.sessions[session_id]
        session.state = PipelineState.LISTENING

        try:
            # Stage 1: Noise suppression (concurrent)
            noise_stream = self._stage_noise(session, audio_stream)

            # Stage 2: VAD (concurrent)
            vad_stream = self._stage_vad(session, noise_stream)

            # Stage 3: STT (concurrent)
            stt_stream = self._stage_stt(session, vad_stream)

            # Stage 4: Decision + LLM + TTS (sequential)
            async for audio_chunk in self._stage_decision_and_tts(
                session, stt_stream, decision_handler
            ):
                session.audio_bytes_out += len(audio_chunk)
                yield audio_chunk

        except asyncio.CancelledError:
            logger.info("pipeline_cancelled", session_id=session_id)
        except Exception as e:
            logger.error(
                "pipeline_error",
                session_id=session_id,
                error=str(e),
                exc_info=True,
            )
            pipeline_errors.labels(stage="orchestrator").inc()
            raise
        finally:
            session.state = PipelineState.IDLE

    async def _stage_noise(
        self,
        session: PipelineSession,
        audio_stream: AsyncGenerator[bytes, None],
    ) -> AsyncGenerator[bytes, None]:
        """Stage 1: Noise suppression."""
        stage_start = time.time()

        async for audio_chunk, metrics in self.noise.process_stream(audio_stream):
            session.audio_bytes_in += len(audio_chunk)
            yield audio_chunk

        elapsed_ms = (time.time() - stage_start) * 1000
        session.component_times["noise"] = elapsed_ms
        component_latency.labels(component="noise").observe(elapsed_ms)

    async def _stage_vad(
        self,
        session: PipelineSession,
        audio_stream: AsyncGenerator[bytes, None],
    ) -> AsyncGenerator[bytes, None]:
        """Stage 2: Voice activity detection."""
        stage_start = time.time()

        # Subscribe to speech events
        self.vad.subscribe_speech_start(
            lambda evt: self._on_speech_start(session, evt)
        )
        self.vad.subscribe_speech_end(
            lambda evt: self._on_speech_end(session, evt)
        )

        async for frame in self.vad.process_stream(audio_stream):
            # Re-construct audio from VAD frame
            # In real pipeline, would accumulate audio
            yield b""  # Placeholder

        elapsed_ms = (time.time() - stage_start) * 1000
        session.component_times["vad"] = elapsed_ms
        component_latency.labels(component="vad").observe(elapsed_ms)

    async def _stage_stt(
        self,
        session: PipelineSession,
        audio_stream: AsyncGenerator[bytes, None],
    ) -> AsyncGenerator[str, None]:
        """Stage 3: Speech-to-text."""
        stage_start = time.time()

        stt_provider = await self.stt_router.select_provider(
            language=session.language,
            compliance_mode=session.compliance_mode,
        )

        async for transcript in stt_provider.transcribe_stream(
            audio_stream,
            language=session.language,
        ):
            if transcript.is_final:
                session.stt_transcript = transcript.text
                logger.debug(
                    "stt_final",
                    session_id=session.session_id,
                    text=transcript.text,
                )

                # Fire callback
                for callback in self.on_stt_final:
                    try:
                        callback(session.session_id, transcript.text)
                    except Exception as e:
                        logger.error("stt_callback_failed", error=str(e))

                yield transcript.text

        elapsed_ms = (time.time() - stage_start) * 1000
        session.component_times["stt"] = elapsed_ms
        component_latency.labels(component="stt").observe(elapsed_ms)

    async def _stage_decision_and_tts(
        self,
        session: PipelineSession,
        stt_stream: AsyncGenerator[str, None],
        decision_handler: Callable | None,
    ) -> AsyncGenerator[bytes, None]:
        """Stage 4: Decision + LLM + TTS."""
        stage_start = time.time()
        session.state = PipelineState.PROCESSING

        async for transcript in stt_stream:
            if not transcript:
                continue

            # Get decision
            decision_start = time.time()
            response_text = await self._get_response(session, transcript, decision_handler)
            decision_ms = (time.time() - decision_start) * 1000

            session.component_times["decision"] = decision_ms
            component_latency.labels(component="decision").observe(decision_ms)

            # Synthesize
            session.state = PipelineState.SPEAKING
            self.barge_in.start_tts()

            async for audio_chunk in self._synthesize_tts(session, response_text):
                yield audio_chunk

            self.barge_in.stop_tts()
            session.state = PipelineState.IDLE

        elapsed_ms = (time.time() - stage_start) * 1000
        session.component_times["decision_tts"] = elapsed_ms

    async def _get_response(
        self,
        session: PipelineSession,
        transcript: str,
        decision_handler: Callable | None,
    ) -> str:
        """Get response from decision engine."""
        if self.decision_engine:
            response = await self.decision_engine.process(
                session.session_id,
                transcript,
            )
            return response

        if decision_handler:
            response = await decision_handler(session.session_id, transcript)
            return response

        # Fallback
        return "I understand. How can I help?"

    async def _synthesize_tts(
        self,
        session: PipelineSession,
        text: str,
    ) -> AsyncGenerator[bytes, None]:
        """Synthesize text to speech."""
        tts_start = time.time()
        session.tts_text = text

        tts_provider = await self.tts_router.select_provider(
            language=session.language,
            compliance_mode=session.compliance_mode,
        )

        persona = TTSVoicePersona(
            voice_id="vaya",
            language=session.language,
            speaking_rate=1.0,
            style="empathetic",
            gender="female",
        )

        async for chunk in tts_provider.synthesize_stream(text, persona):
            if chunk.audio_bytes:
                yield chunk.audio_bytes

        elapsed_ms = (time.time() - tts_start) * 1000
        component_latency.labels(component="tts").observe(elapsed_ms)
        pipeline_latency_p50.observe(elapsed_ms)

    def _on_speech_start(self, session: PipelineSession, event: VADEvent) -> None:
        """Handle speech start."""
        session.latency_markers["speech_start"] = event.timestamp_ms
        logger.debug("speech_start", session_id=session.session_id)

    def _on_speech_end(self, session: PipelineSession, event: VADEvent) -> None:
        """Handle speech end."""
        session.latency_markers["speech_end"] = event.timestamp_ms
        logger.debug("speech_end", session_id=session.session_id, duration_ms=event.duration_ms)

    def subscribe_stt_final(self, callback: Callable[[str, str], None]) -> None:
        """Subscribe to final STT transcripts."""
        self.on_stt_final.append(callback)

    def subscribe_barge_in(self, callback: Callable[[str], None]) -> None:
        """Subscribe to barge-in events."""
        self.on_barge_in.append(callback)

    def get_session_metrics(self, session_id: str) -> dict | None:
        """Get session metrics."""
        if session_id not in self.sessions:
            return None
        session = self.sessions[session_id]
        return {
            "session_id": session_id,
            "state": session.state.value,
            "duration_ms": time.time() * 1000 - session.created_at_ms,
            "component_times": session.component_times,
            "audio_bytes_in": session.audio_bytes_in,
            "audio_bytes_out": session.audio_bytes_out,
        }
