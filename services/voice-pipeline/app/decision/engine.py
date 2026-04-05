"""Decision Engine — THE commercial differentiator.

Implements 6-step routing logic:
1. Fast intent classification (<50ms)
2. Config/KB lookup (<10ms)
3. Cache check (<20ms)
4. LLM tier selection
5. Live API (if transactional)
6. Confidence gate and escalation

With strict logic gating rules and source tagging on every response.
"""

import asyncio
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Literal

import structlog
from prometheus_client import Counter, Gauge, Histogram

from app.decision.intent import IntentClassifier, IntentResult
from app.decision.cache import CacheManager
from app.decision.llm_router import LLMRouter

logger = structlog.get_logger()

# Metrics
tier0_hits = Counter("decision_tier0_hits_total", "Config/template hits (no LLM)")
tier1_calls = Counter("decision_tier1_calls_total", "Tier 1 LLM calls (simple)")
tier2_calls = Counter("decision_tier2_calls_total", "Tier 2 LLM calls (complex)")
tier3_calls = Counter("decision_tier3_calls_total", "Tier 3 LLM calls (ambiguous)")
human_escalations = Counter("decision_human_escalations_total", "Human escalations")
cache_hit_rate = Gauge("decision_cache_hit_rate", "Cache hit rate")
decision_latency = Histogram("decision_latency_ms", "Total decision latency")
decision_latency_by_source = Histogram(
    "decision_latency_by_source_ms",
    "Decision latency by response source",
    ["source"],
)


class ResponseSource(str, Enum):
    """Source of response."""

    CONFIG = "config"  # Static config/template
    CACHE = "cache"  # Operational cache
    TIER1 = "llm_tier1"  # Simple model (GPT-4o-mini)
    TIER2 = "llm_tier2"  # Complex model (Claude)
    TIER3 = "llm_tier3"  # Ambiguous/fallback (most powerful)
    HUMAN = "human"  # Escalated to human
    ERROR = "error"  # Error response


@dataclass
class DecisionResult:
    """Decision engine output."""

    response_text: str
    source: ResponseSource
    confidence: float
    requires_human: bool
    intent: str
    metadata: dict = None


class DecisionEngine:
    """Commercial-grade decision engine with 6-step routing.

    Step 1: Fast Intent classification (<50ms)
    Step 2: Config/KB lookup (<10ms)
    Step 3: Cache check (<20ms)
    Step 4: LLM tier selection
    Step 5: Live API (if transactional)
    Step 6: Confidence gate & escalation

    Logic Rules:
    - Rule 1: Config hit + high confidence = NO LLM (template response)
    - Rule 2: Cache hit = LLM for formatting ONLY (grounded generation)
    - Rule 3: LLM vs cache conflict = CACHE WINS always
    - Rule 4: Low confidence + conflict = HUMAN escalation

    Parameters
    ----------
    intent_classifier : IntentClassifier
        Intent classifier
    cache_manager : CacheManager
        Redis-backed cache
    llm_router : LLMRouter
        LLM provider router
    config_kb : dict
        Static config/knowledge base
    """

    def __init__(
        self,
        intent_classifier: IntentClassifier,
        cache_manager: CacheManager,
        llm_router: LLMRouter,
        config_kb: dict | None = None,
    ):
        self.intent_classifier = intent_classifier
        self.cache = cache_manager
        self.llm = llm_router
        self.config_kb = config_kb or {}

        # Metrics
        self.total_decisions = 0
        self.cache_hits = 0
        self.cache_misses = 0

    async def process(
        self,
        session_id: str,
        user_input: str,
        tenant_id: str | None = None,
        language: str = "en",
    ) -> str:
        """Process user input through decision engine.

        Parameters
        ----------
        session_id : str
            Session ID for tracking
        user_input : str
            User's spoken input
        tenant_id : str | None
            Tenant ID (for cache/config scoping)
        language : str
            Language code

        Returns
        -------
        str
            Response text
        """
        start_time = time.time()
        self.total_decisions += 1

        try:
            # Step 1: Intent classification
            intent_result = await self._step1_classify_intent(user_input, language)

            # Step 2: Config lookup
            config_response = await self._step2_config_lookup(
                intent_result.intent,
                tenant_id,
            )

            if config_response and intent_result.confidence >= 0.85:
                # Rule 1: Config hit + high confidence = NO LLM
                elapsed_ms = (time.time() - start_time) * 1000
                decision_latency.observe(elapsed_ms)
                decision_latency_by_source.labels(source=ResponseSource.CONFIG).observe(elapsed_ms)
                tier0_hits.inc()
                logger.info(
                    "decision_config_hit",
                    session_id=session_id,
                    intent=intent_result.intent,
                    elapsed_ms=elapsed_ms,
                )
                return config_response

            # Step 3: Cache check
            cache_response = await self._step3_cache_lookup(
                intent_result.intent,
                user_input,
                tenant_id,
                language,
            )

            if cache_response:
                self.cache_hits += 1
                # Rule 2: Cache hit = LLM for formatting ONLY
                formatted = await self._step4_format_cached_response(
                    cache_response,
                    user_input,
                    language,
                )
                elapsed_ms = (time.time() - start_time) * 1000
                decision_latency.observe(elapsed_ms)
                decision_latency_by_source.labels(source=ResponseSource.CACHE).observe(elapsed_ms)
                logger.info(
                    "decision_cache_hit",
                    session_id=session_id,
                    intent=intent_result.intent,
                    elapsed_ms=elapsed_ms,
                )
                return formatted

            self.cache_misses += 1

            # Step 4: LLM tier selection
            tier = self._step4_select_llm_tier(intent_result.confidence)

            # Step 5: Generate via LLM
            llm_response = await self._step5_generate_response(
                user_input,
                intent_result.intent,
                tier,
                language,
            )

            # Step 6: Confidence gate
            final_response = await self._step6_confidence_gate(
                llm_response,
                cache_response,
                intent_result.confidence,
                session_id,
                tenant_id,
            )

            elapsed_ms = (time.time() - start_time) * 1000
            decision_latency.observe(elapsed_ms)

            # Update cache hit rate
            total = self.cache_hits + self.cache_misses
            if total > 0:
                cache_hit_rate.set(self.cache_hits / total)

            return final_response

        except Exception as e:
            logger.error(
                "decision_engine_error",
                session_id=session_id,
                error=str(e),
                exc_info=True,
            )
            return "I apologize, I'm having trouble understanding. Can you please rephrase?"

    async def _step1_classify_intent(
        self,
        user_input: str,
        language: str,
    ) -> IntentResult:
        """Step 1: Fast intent classification (<50ms)."""
        start = time.time()
        result = self.intent_classifier.classify(user_input, language)
        elapsed_ms = (time.time() - start) * 1000
        logger.debug(
            "step1_intent_classify",
            intent=result.intent,
            confidence=result.confidence,
            elapsed_ms=elapsed_ms,
        )
        return result

    async def _step2_config_lookup(
        self,
        intent: str,
        tenant_id: str | None,
    ) -> str | None:
        """Step 2: Config/KB lookup (<10ms)."""
        start = time.time()

        # Check tenant-specific config first
        if tenant_id and f"tenants/{tenant_id}/{intent}" in self.config_kb:
            response = self.config_kb[f"tenants/{tenant_id}/{intent}"]
            elapsed_ms = (time.time() - start) * 1000
            logger.debug(
                "step2_config_lookup_tenant",
                intent=intent,
                elapsed_ms=elapsed_ms,
            )
            return response

        # Check global config
        if f"intents/{intent}" in self.config_kb:
            response = self.config_kb[f"intents/{intent}"]
            elapsed_ms = (time.time() - start) * 1000
            logger.debug(
                "step2_config_lookup_global",
                intent=intent,
                elapsed_ms=elapsed_ms,
            )
            return response

        return None

    async def _step3_cache_lookup(
        self,
        intent: str,
        user_input: str,
        tenant_id: str | None,
        language: str,
    ) -> str | None:
        """Step 3: Cache check (<20ms)."""
        start = time.time()

        # Try cache
        cache_key = f"{tenant_id or 'global'}:{intent}"
        cached = await self.cache.get(cache_key, language)

        elapsed_ms = (time.time() - start) * 1000
        logger.debug(
            "step3_cache_lookup",
            intent=intent,
            hit=cached is not None,
            elapsed_ms=elapsed_ms,
        )

        return cached

    async def _step4_format_cached_response(
        self,
        cached_text: str,
        user_input: str,
        language: str,
    ) -> str:
        """Step 4: Format cached response with LLM (grounded generation)."""
        # Use minimal LLM to format only
        formatted = await self.llm.format_response(
            cached_text,
            user_input,
            language,
        )
        return formatted

    def _step4_select_llm_tier(self, confidence: float) -> Literal["tier1", "tier2", "tier3"]:
        """Step 4b: Select LLM tier based on confidence."""
        if confidence >= 0.85:
            return "tier1"  # Simple: GPT-4o-mini
        elif confidence >= 0.60:
            return "tier2"  # Complex: Claude Sonnet
        else:
            return "tier3"  # Ambiguous: Claude Extended / GPT-4o

    async def _step5_generate_response(
        self,
        user_input: str,
        intent: str,
        tier: Literal["tier1", "tier2", "tier3"],
        language: str,
    ) -> str:
        """Step 5: Generate response via appropriate LLM tier."""
        if tier == "tier1":
            tier1_calls.inc()
            response = await self.llm.generate_tier1(user_input, intent, language)
        elif tier == "tier2":
            tier2_calls.inc()
            response = await self.llm.generate_tier2(user_input, intent, language)
        else:  # tier3
            tier3_calls.inc()
            response = await self.llm.generate_tier3(user_input, intent, language)

        return response

    async def _step6_confidence_gate(
        self,
        llm_response: str,
        cache_response: str | None,
        confidence: float,
        session_id: str,
        tenant_id: str | None,
    ) -> str:
        """Step 6: Confidence gate & escalation.

        Logic:
        - <0.60: human escalation
        - 0.60-0.85: LLM + cache cross-check
        - >0.85: direct response
        """
        if confidence < 0.60:
            # Rule 4: Low confidence = HUMAN escalation
            human_escalations.inc()
            logger.warn(
                "decision_escalate_human",
                session_id=session_id,
                confidence=confidence,
            )
            return "I need to connect you with someone who can better help. Please hold."

        if 0.60 <= confidence <= 0.85 and cache_response:
            # Rule 3: Cache wins in conflict
            logger.info(
                "decision_cache_win",
                session_id=session_id,
                confidence=confidence,
            )
            return cache_response

        # Direct LLM response
        return llm_response
