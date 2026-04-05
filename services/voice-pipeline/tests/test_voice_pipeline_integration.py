"""Integration tests for voice pipeline components."""

import asyncio
import pytest

from app.pipeline import (
    SileroVADProcessor,
    NoiseProcessor,
    BargeInController,
    FillerInjector,
    VoicePipelineOrchestrator,
)
from app.decision import (
    IntentClassifier,
    CacheManager,
    DecisionEngine,
)


class TestVoiceActivityDetection:
    """Test VAD processor."""

    @pytest.mark.asyncio
    async def test_vad_initialization(self):
        """Test VAD processor initialization."""
        vad = SileroVADProcessor(sample_rate=16000, min_silence_duration_ms=600)
        assert vad.sample_rate == 16000
        assert vad.min_silence_duration_ms == 600
        assert vad.frame_samples == 320  # 20ms at 16kHz

    def test_vad_state_transitions(self):
        """Test VAD state machine."""
        vad = SileroVADProcessor()
        assert not vad.in_speech
        assert vad.false_positive_count == 0

    def test_vad_metrics(self):
        """Test VAD metrics collection."""
        vad = SileroVADProcessor()
        metrics = vad.get_metrics()
        assert "false_positive_count" in metrics
        assert "total_detections" in metrics
        assert "false_positive_rate" in metrics


class TestNoiseProcessor:
    """Test noise suppression."""

    @pytest.mark.asyncio
    async def test_noise_initialization(self):
        """Test noise processor initialization."""
        noise = NoiseProcessor(sample_rate=16000)
        assert noise.sample_rate == 16000
        assert noise.frame_samples == 320

    @pytest.mark.asyncio
    async def test_noise_normalization(self):
        """Test audio normalization."""
        import numpy as np

        noise = NoiseProcessor(target_db=-20.0)
        audio = np.random.randn(320).astype(np.float32) * 0.1
        normalized = noise._normalize_audio(audio)
        assert normalized.shape == audio.shape
        assert np.max(np.abs(normalized)) <= 0.99

    def test_noise_metrics(self):
        """Test noise metrics."""
        noise = NoiseProcessor()
        metrics = noise.get_metrics()
        assert "frames_processed" in metrics
        assert "noise_suppressed_count" in metrics
        assert "suppression_rate" in metrics


class TestBargeIn:
    """Test barge-in detection."""

    def test_barge_in_initialization(self):
        """Test barge-in controller initialization."""
        controller = BargeInController(min_barge_in_duration_ms=500)
        assert not controller.is_playing_tts
        assert controller.barge_in_count == 0

    def test_barge_in_state(self):
        """Test barge-in state management."""
        controller = BargeInController()
        controller.start_tts()
        assert controller.is_playing_tts

        controller.stop_tts()
        assert not controller.is_playing_tts

    @pytest.mark.asyncio
    async def test_barge_in_trigger(self):
        """Test barge-in triggering."""
        controller = BargeInController(min_barge_in_duration_ms=200)
        controller.start_tts()

        # Trigger barge-in with sufficient duration
        event = await controller.on_speech_detected(
            speech_start_timestamp_ms=1000,
            duration_ms=300,
            confidence=0.8,
        )

        assert event.triggered
        assert controller.barge_in_count == 1

    def test_barge_in_metrics(self):
        """Test barge-in metrics."""
        controller = BargeInController()
        metrics = controller.get_metrics()
        assert "barge_in_count" in metrics
        assert "false_barge_in_count" in metrics
        assert "false_positive_rate" in metrics


class TestFillerInjector:
    """Test filler phrase injection."""

    def test_filler_initialization(self):
        """Test filler injector initialization."""
        filler = FillerInjector(delay_threshold_ms=500)
        assert filler.delay_threshold_ms == 500
        assert "en" in filler.fillers_by_language
        assert "hi" in filler.fillers_by_language

    def test_filler_selection(self):
        """Test filler selection (round-robin)."""
        filler = FillerInjector()
        filler1 = filler.get_next_filler("en")
        filler2 = filler.get_next_filler("en")
        filler3 = filler.get_next_filler("en")

        assert filler1 is not None
        assert filler2 is not None
        assert filler3 is not None
        # Should cycle through different fillers
        assert filler1.text != filler2.text or len(filler.fillers_by_language["en"]) == 1

    @pytest.mark.asyncio
    async def test_filler_delay_check(self):
        """Test filler delay checking."""
        filler = FillerInjector(delay_threshold_ms=500)
        should_inject = await filler.should_inject_filler(elapsed_ms=600)
        assert should_inject

        should_not_inject = await filler.should_inject_filler(elapsed_ms=300)
        assert not should_not_inject

    def test_filler_custom_registration(self):
        """Test custom filler registration."""
        import asyncio

        filler = FillerInjector()
        initial_count = len(filler.fillers_by_language["en"])

        # Register custom filler
        asyncio.run(
            filler.register_custom_filler(
                language="en",
                text="Custom filler",
                audio_bytes=b"fake_audio",
                duration_ms=500,
            )
        )

        assert len(filler.fillers_by_language["en"]) == initial_count + 1


class TestIntentClassifier:
    """Test intent classification."""

    def test_intent_classifier_initialization(self):
        """Test classifier initialization."""
        classifier = IntentClassifier()
        assert classifier.patterns is not None
        assert "hours" in classifier.patterns
        assert "booking" in classifier.patterns

    def test_intent_classification_english(self):
        """Test English intent classification."""
        classifier = IntentClassifier()

        # Test hours intent
        result = classifier.classify("What are your hours?", language="en")
        assert result.intent == "hours"
        assert result.confidence >= 0.8

        # Test booking intent
        result = classifier.classify("I want to book an appointment", language="en")
        assert result.intent == "booking"
        assert result.confidence >= 0.8

    def test_intent_classification_hindi(self):
        """Test Hindi intent classification."""
        classifier = IntentClassifier()

        result = classifier.classify("Aap kab khule ho?", language="hi")
        assert result.intent == "hours"
        assert result.confidence >= 0.8

    def test_entity_extraction(self):
        """Test entity extraction."""
        classifier = IntentClassifier()
        result = classifier.classify(
            "Can I speak with Dr. Smith tomorrow at 2:30pm?",
            language="en",
        )
        assert "provider_name" in result.entities or "time" in result.entities


class TestCacheManager:
    """Test Redis cache manager."""

    @pytest.mark.asyncio
    async def test_cache_manager_initialization(self):
        """Test cache manager initialization."""
        cache = CacheManager(redis_url="redis://localhost:6379/0")
        # Note: will fail if Redis not running, but that's okay for unit test
        assert cache.ttl_config is not None
        assert cache.ttl_config["hours"] == 3600

    def test_cache_ttl_config(self):
        """Test TTL configuration."""
        cache = CacheManager()
        assert cache.ttl_config["schedule"] == 300
        assert cache.ttl_config["hours"] == 3600
        assert cache.ttl_config["provider"] == 900

    def test_query_hash(self):
        """Test query hashing."""
        cache = CacheManager()
        hash1 = cache.hash_query("What are your hours?")
        hash2 = cache.hash_query("What are your hours?")
        hash3 = cache.hash_query("When are you open?")

        assert hash1 == hash2  # Same query = same hash
        assert hash1 != hash3  # Different query = different hash
        assert len(hash1) == 8  # MD5 truncated to 8 chars


class TestDecisionEngine:
    """Test decision engine."""

    def test_decision_engine_initialization(self):
        """Test decision engine initialization."""
        classifier = IntentClassifier()
        cache = CacheManager()
        from app.decision import LLMRouter

        llm = LLMRouter()
        engine = DecisionEngine(
            intent_classifier=classifier,
            cache_manager=cache,
            llm_router=llm,
        )
        assert engine.intent_classifier is not None
        assert engine.cache is not None
        assert engine.llm is not None

    def test_decision_intent_routing(self):
        """Test intent classification in decision engine."""
        from app.decision import LLMRouter

        classifier = IntentClassifier()
        cache = CacheManager()
        llm = LLMRouter()
        engine = DecisionEngine(
            intent_classifier=classifier,
            cache_manager=cache,
            llm_router=llm,
        )

        # Test intent classification
        result = classifier.classify("What are your hours?", language="en")
        assert result.intent == "hours"


class TestPipelineOrchestrator:
    """Test pipeline orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_initialization(self):
        """Test orchestrator initialization."""
        orchestrator = VoicePipelineOrchestrator(
            latency_target_p50_ms=800,
        )
        assert orchestrator.vad is not None
        assert orchestrator.noise is not None
        assert orchestrator.barge_in is not None

    @pytest.mark.asyncio
    async def test_session_creation(self):
        """Test session creation."""
        orchestrator = VoicePipelineOrchestrator()
        session = await orchestrator.create_session(language="en")

        assert session.session_id is not None
        assert session.language == "en"
        assert session.is_active

    @pytest.mark.asyncio
    async def test_session_management(self):
        """Test session lifecycle."""
        orchestrator = VoicePipelineOrchestrator()
        session = await orchestrator.create_session(language="hi")

        # Get session metrics
        metrics = orchestrator.get_session_metrics(session.session_id)
        assert metrics is not None
        assert metrics["session_id"] == session.session_id

        # End session
        end_metrics = await orchestrator.end_session(session.session_id)
        assert "duration_ms" in end_metrics


class TestPromptTemplates:
    """Test prompt templates."""

    def test_prompt_templates_exist(self):
        """Test that prompt templates are defined."""
        from app.decision.prompt_templates import (
            SYSTEM_PROMPT_HOSPITAL_HINDI,
            SYSTEM_PROMPT_HOSPITAL_ENGLISH,
            SYSTEM_PROMPT_HOTEL_ENGLISH,
        )

        assert len(SYSTEM_PROMPT_HOSPITAL_HINDI) > 0
        assert len(SYSTEM_PROMPT_HOSPITAL_ENGLISH) > 0
        assert len(SYSTEM_PROMPT_HOTEL_ENGLISH) > 0

    def test_get_system_prompt(self):
        """Test getting system prompt."""
        from app.decision.prompt_templates import get_system_prompt

        prompt_hi = get_system_prompt(domain="hospital", language="hi")
        prompt_en = get_system_prompt(domain="hospital", language="en")

        assert "hi" in prompt_hi.lower() or "hindi" in prompt_hi.lower()
        assert len(prompt_en) > 0

    def test_grounded_prompt_template(self):
        """Test grounded prompt generation."""
        from app.decision.prompt_templates import get_grounded_prompt

        prompt = get_grounded_prompt(
            cached_text="Hospital is open 8am-6pm",
            user_input="What are your hours?",
        )

        assert "cached" in prompt.lower() or "format" in prompt.lower()
        assert "8am-6pm" in prompt


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
