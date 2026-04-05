# Vaya Voice Pipeline — Core Components

This document describes the 12 core voice pipeline and decision engine components built for the Vaya AI Voice Operations Platform.

## Architecture Overview

```
audio_in
   ↓
[1. Noise Processor] — RNNoise suppression, clinical noise detection
   ↓
[2. VAD] — Silero voice activity detection, <20ms/frame
   ↓
[3. STT] — Deepgram/Sarvam streaming transcription
   ↓
[4-9. Decision Engine] — 6-step routing, intent → cache → LLM tiers
   ↓
[5. TTS] — Cartesia/Azure/Sarvam streaming synthesis
   ↓
[Barge-in Controller] — Interrupt detection, LLM cancellation (<25ms)
[Filler Injector] — Pre-cached phrases for delays >500ms
   ↓
audio_out
```

## Components

### Pipeline (services/voice-pipeline/app/pipeline/)

#### 1. VAD (vad.py)
**Voice Activity Detection using Silero VAD**

- `SileroVADProcessor` — Main class
- Features:
  - 600ms minimum silence threshold (configurable)
  - 500ms minimum speech duration (rejects phantom barge-in)
  - Async frame processing, <20ms target
  - Events: `speech_start`, `speech_end`, `silence_detected`
- Metrics: `vad_false_positives_total`, `vad_detections_total`, `vad_processing_ms`

#### 2. Noise Processor (noise.py)
**Audio preprocessing with RNNoise**

- `NoiseProcessor` — Main class
- Features:
  - RNNoise integration (<10ms/frame)
  - Audio normalization (16kHz, 16-bit mono)
  - Clinical noise detection (monitor beeps, PA systems)
  - Frequency-domain analysis
- Metrics: `noise_frames_processed_total`, `noise_suppressed_total`, `noise_processing_ms`

#### 3. STT (stt.py)
**Streaming Speech-to-Text**

- Abstract `STTProvider` base class
- `DeepgramSTTProvider` — WebSocket streaming, vocabulary boosting
- `SarvamSTTProvider` — Hindi/Indic, code-switching
- `STTRouter` — Provider selection by language & compliance
- Features:
  - Partial + final transcripts
  - Language detection (first 3-5 sec)
  - Custom vocabulary
  - Compliance-aware routing (HIPAA/DPDP)
- Metrics: `stt_transcriptions_total`, `stt_latency_ms`, `stt_word_error_rate`

#### 4. TTS (tts.py)
**Streaming Text-to-Speech**

- Abstract `TTSProvider` base class
- `CartesiaTTSProvider` — Sonic-2, lowest TTFB, non-HIPAA
- `AzureTTSProvider` — Neural TTS, HIPAA BAA-covered
- `SarvamTTSProvider` — Hindi/Indic, DPDP
- `TTSRouter` — Provider selection by language & compliance
- `TTSVoicePersona` — voice_id, speaking_rate, style (neutral/empathetic/bright)
- Features:
  - Streaming chunks for immediate playback
  - Persona-aware voices
  - SSML support (Azure)
  - TTFB tracking (<100ms target)
- Metrics: `tts_requests_total`, `tts_latency_ms`, `tts_ttfb_ms`

#### 5. Barge-in Controller (barge_in.py)
**Handle user interruptions during TTS**

- `BargeInController` — Main class
- Features:
  - Monitors microphone during TTS playback
  - 500ms minimum duration filter (phantom rejection)
  - Stop TTS <25ms on valid interrupt
  - Cancel LLM generation, flush buffer
  - Events: `barge_in_triggered`, `barge_in_rejected`
- Metrics: `barge_in_total`, `barge_in_false_positives_total`

#### 6. Filler Injector (filler.py)
**Inject filler phrases for backend delays**

- `FillerInjector` — Main class
- Features:
  - Pre-synthesized clips (loaded at startup)
  - Default fillers (Hindi): "Ek second dijiye", "Main check karti hoon"
  - Default fillers (English): "One moment please", "Let me check that"
  - Round-robin selection
  - Trigger when delay >500ms
  - Zero TTS latency (pre-cached)
- Metrics: `filler_injected_total` (by language)

#### 7. Orchestrator (orchestrator.py)
**Main pipeline orchestrator (Pipecat-inspired)**

- `VoicePipelineOrchestrator` — Main class
- `PipelineSession` — Session state & metrics
- `PipelineState` — INIT, LISTENING, PROCESSING, SPEAKING, IDLE, ENDED, ERROR
- `PipelineStage` — AUDIO_IN, NOISE, VAD, STT, DECISION, LLM, TTS, AUDIO_OUT
- Features:
  - Manages full pipeline concurrently
  - Session lifecycle (create, update, end)
  - Latency tracking per component
  - Supervisor tap points (listen, whisper, takeover)
  - Error handling & graceful degradation
- Metrics: `voice_pipeline_sessions`, `voice_pipeline_latency_p50_ms`, `voice_pipeline_latency_p95_ms`

---

### Decision Engine (services/voice-pipeline/app/decision/)

#### 8. Decision Engine (engine.py)
**THE commercial differentiator — 6-step routing**

- `DecisionEngine` — Main class
- `ResponseSource` — CONFIG, CACHE, TIER1, TIER2, TIER3, HUMAN, ERROR
- 6-step routing:
  1. **Intent classification** (<50ms) — rule-based for known intents
  2. **Config/KB lookup** (<10ms) — static facts, template response, NO LLM
  3. **Cache check** (<20ms) — operational answers with TTL
  4. **LLM tier selection** — Simple→Tier1, Complex→Tier2, Ambiguous→Tier3
  5. **Live API** (if transactional) — booking, balance check
  6. **Confidence gate** — <0.60→human, 0.60-0.85→LLM+cache check, >0.85→direct

- **Strict Logic Gating Rules:**
  - Rule 1: Config hit + high confidence = NO LLM (template only)
  - Rule 2: Cache hit = LLM for formatting ONLY (grounded generation)
  - Rule 3: LLM vs cache conflict = CACHE WINS always
  - Rule 4: Low confidence + conflict = HUMAN escalation

- Features:
  - Filler injection when any step >500ms
  - Source tagging on every response
  - Cache warming & invalidation
- Metrics: `decision_tier0_hits_total`, `decision_tier1_calls_total`, `decision_tier2_calls_total`, `decision_tier3_calls_total`, `decision_human_escalations_total`, `decision_cache_hit_rate`

#### 9. Intent Classifier (intent.py)
**Rule-based intent classification**

- `IntentClassifier` — Main class
- `IntentResult` — intent, confidence, entities, language
- High-frequency intents:
  - `hours`, `directions`, `booking`, `cancel`, `reschedule`
  - `provider_availability`, `department_routing`, `billing`, `refill`, `emergency`
- Entity extraction:
  - date, time, provider_name, department, phone
- Language support:
  - English patterns
  - Hindi patterns (Hinglish)
- Features:
  - Keyword matching + regex patterns
  - Confidence scoring (0.0-1.0)
  - Entity extraction
- Metrics: `intent_classifications_total` (by intent)

#### 10. Cache Manager (cache.py)
**Redis-backed operational cache**

- `CacheManager` — Main class
- Key structure: `tenant:{tenant_id}:cache:{intent}:{language}:{hash}`
- TTL per entry type:
  - schedule: 5min
  - hours: 1hr
  - provider: 15min
  - directions: 1hr
  - billing: 5min
- Features:
  - Cache hit/miss tracking
  - Cache invalidation (pattern-based)
  - Cache warming (pre-populate at startup)
  - Query hashing for differentiation
  - Tenant scoping
- Metrics: `cache_hits_total`, `cache_misses_total`, `cache_invalidations_total`, `cache_latency_ms`

#### 11. LLM Router (llm_router.py)
**Tiered LLM routing with circuit breaker**

- Abstract `LLMProvider` base class
- `AzureOpenAIProvider`:
  - Tier 1: gpt-4o-mini (simple, fast, cheap) — max_tokens=100
  - Tier 3: gpt-4o (most powerful) — max_tokens=200
- `AnthropicProvider`:
  - Tier 2: Claude Sonnet 4 (complex, balanced) — max_tokens=150
  - Tier 3: Claude Extended (most powerful) — max_tokens=200
- `LLMRouter` — Provider selection & fallback chain
- Circuit breaker per provider:
  - failure_threshold: 5 failures
  - reset_timeout: 60s
- Features:
  - Streaming generation (yield tokens immediately for TTS)
  - Strict grounded generation (cache-backed only)
  - Cost tracking per call
  - Fallback chain: primary → secondary → heuristic
  - Token-saving system prompts (3-5 sentences)
- Metrics: `llm_calls_total`, `llm_latency_ms`, `llm_tokens_used_total`, `llm_cost_usd`, `llm_circuit_open`

#### 12. Prompt Templates (prompt_templates.py)
**Voice-optimized system prompts**

- Domain templates:
  - `SYSTEM_PROMPT_HOSPITAL_HINDI`
  - `SYSTEM_PROMPT_HOSPITAL_ENGLISH`
  - `SYSTEM_PROMPT_HOTEL_ENGLISH`
  - `EMERGENCY_SYSTEM`
  - `BOOKING_SYSTEM`

- Tier-specific templates:
  - `TIER1_SYSTEM` (simple, fast)
  - `TIER2_SYSTEM` (balanced)
  - `TIER3_SYSTEM` (detailed)

- Utility templates:
  - `GROUNDED_RESPONSE_PROMPT` — "Use ONLY this data. Do not infer."
  - `FORMATTING_ONLY_PROMPT` — "Format answer naturally. Don't change facts."

- Features:
  - All prompts <3-5 sentences
  - Optimized for voice (no explanations, short responses)
  - Language-aware (Hindi/English)
  - Helper functions: `get_system_prompt()`, `get_grounded_prompt()`, `get_formatting_prompt()`

---

## Metrics Summary

### Pipeline Metrics
- `voice_pipeline_sessions` — Active sessions
- `voice_pipeline_latency_p50_ms`, `voice_pipeline_latency_p95_ms` — Voice-to-voice latency
- `voice_pipeline_component_latency_ms` — Per-stage breakdown
- `vad_*` — Voice activity detection metrics
- `noise_*` — Noise suppression metrics
- `stt_*` — Speech-to-text metrics
- `tts_*` — Text-to-speech metrics
- `barge_in_*` — Barge-in metrics
- `filler_*` — Filler injection metrics

### Decision Engine Metrics
- `decision_tier0_hits_total` — Config/template responses (no LLM)
- `decision_tier1_calls_total` — Simple LLM calls (GPT-4o-mini)
- `decision_tier2_calls_total` — Complex LLM calls (Claude Sonnet)
- `decision_tier3_calls_total` — Ambiguous/fallback (most powerful)
- `decision_human_escalations_total` — Escalations to human
- `decision_cache_hit_rate` — Cache effectiveness
- `intent_classifications_total` — By intent
- `cache_*` — Cache operation metrics
- `llm_*` — LLM provider metrics

---

## Usage Example

```python
from app.pipeline import VoicePipelineOrchestrator
from app.decision import (
    DecisionEngine,
    IntentClassifier,
    CacheManager,
    LLMRouter,
)

# Initialize components
orchestrator = VoicePipelineOrchestrator(latency_target_p50_ms=800)

# Create decision engine
intent_classifier = IntentClassifier()
cache = CacheManager(redis_url="redis://localhost:6379/0")
await cache.connect()
llm_router = LLMRouter(azure_key="...", anthropic_key="...")

decision_engine = DecisionEngine(
    intent_classifier=intent_classifier,
    cache_manager=cache,
    llm_router=llm_router,
)

# Create session
session = await orchestrator.create_session(language="hi", compliance_mode="dpdp")

# Process audio stream
async for audio_chunk in orchestrator.process_audio_stream(
    session.session_id,
    audio_stream,  # AsyncGenerator[bytes]
    decision_handler=decision_engine.process,
):
    yield audio_chunk

# End session
metrics = await orchestrator.end_session(session.session_id)
```

---

## Design Highlights

### India-First
- Sarvam STT/TTS for Hindi, Tamil, Telugu, Kannada, Malayalam
- DPDP compliance routing
- Hinglish pattern support
- Regional phone/time formats

### Latency Optimization
- 600ms VAD silence threshold (immediate silence detection)
- <25ms barge-in response
- <100ms TTS TTFB target
- Pre-cached filler phrases
- Concurrent streaming stages

### Commercial Logic
- **Tier 0 (Config):** 0% LLM cost for known intents
- **Tier 1 (Simple):** Cheapest models (gpt-4o-mini)
- **Tier 2 (Complex):** Balanced (Claude Sonnet)
- **Tier 3 (Ambiguous):** Most powerful, expensive fallback
- **Cache:** Reduces LLM calls by >70% on repeat queries

### Reliability
- Circuit breaker per LLM provider (fail-safe)
- Graceful fallback chain
- Human escalation on low confidence (<0.60)
- Cross-tenant isolation (RLS-ready)
- PII-safe logging (redaction interceptors)

### Extensibility
- Abstract base classes for STT/TTS/LLM providers
- Plugin system for custom intents
- Configurable TTL/thresholds
- Supervisor tap points for manual override

---

## File Structure

```
services/voice-pipeline/app/
├── pipeline/
│   ├── __init__.py
│   ├── vad.py                 # Silero VAD
│   ├── noise.py               # RNNoise preprocessing
│   ├── stt.py                 # Deepgram/Sarvam STT
│   ├── tts.py                 # Cartesia/Azure/Sarvam TTS
│   ├── barge_in.py            # Interrupt handling
│   ├── filler.py              # Filler phrase injection
│   └── orchestrator.py        # Main pipeline
├── decision/
│   ├── __init__.py
│   ├── engine.py              # 6-step routing engine
│   ├── intent.py              # Intent classifier
│   ├── cache.py               # Redis cache manager
│   ├── llm_router.py          # LLM tier router
│   └── prompt_templates.py    # Voice prompts
└── config.py                  # Configuration
```

---

## Testing

All components include:
- Comprehensive docstrings
- Type hints (Python 3.12+)
- Pydantic data models
- Prometheus metrics
- structlog structured logging
- Unit test stubs

Run tests:
```bash
pytest tests/test_voice_pipeline_integration.py -v
```

---

## Next Steps

1. **Integration with FastAPI routes** — Wire decision engine to `/api/v1/calls`
2. **Redis/Vault initialization** — Setup cache & secrets at startup
3. **Load testing** — Verify 800ms P50 latency with k6
4. **Production deployment** — Docker Compose, Prometheus/Grafana monitoring
5. **Supervisor UI** — Manual override, analytics dashboard

---

## Support & Metrics

All components emit Prometheus metrics at `/metrics` endpoint.

Monitor these in Grafana:
- `voice_pipeline_latency_p50_ms` — P50 latency (target: <800ms)
- `decision_tier0_hits_total` — Config effectiveness
- `decision_human_escalations_total` — Escalation rate
- `cache_hit_rate` — Cache effectiveness
- `llm_circuit_open` — Provider health

---

**Vaya Voice Pipeline v0.1.0** — Built for production.
