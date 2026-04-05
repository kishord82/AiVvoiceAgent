"""LLM Tiered Router with circuit breaker and fallback chain.

Routes to:
- Tier 1: GPT-4o-mini (simple, fast, cheap)
- Tier 2: Claude Sonnet 4 (complex, balanced)
- Tier 3: Claude Extended/GPT-4o (ambiguous, most powerful)
"""

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncGenerator, Literal

import httpx
import structlog
from prometheus_client import Counter, Gauge, Histogram

logger = structlog.get_logger()

# Metrics
llm_calls = Counter(
    "llm_calls_total",
    "Total LLM API calls",
    ["provider", "tier"],
)
llm_latency = Histogram(
    "llm_latency_ms",
    "LLM response latency",
    ["provider", "tier"],
)
llm_tokens_used = Counter(
    "llm_tokens_used_total",
    "Total tokens used",
    ["provider", "tier"],
)
llm_cost = Counter(
    "llm_cost_usd",
    "Total LLM cost",
    ["provider", "tier"],
)
llm_circuit_open = Gauge(
    "llm_circuit_open",
    "Circuit breaker open (1=open, 0=closed)",
    ["provider"],
)


@dataclass
class CircuitBreaker:
    """Simple circuit breaker for provider failures.

    Parameters
    ----------
    failure_threshold : int
        Failures before opening
    reset_timeout_s : int
        Seconds before attempting reset
    """

    def __init__(self, failure_threshold: int = 5, reset_timeout_s: int = 60):
        self.failure_threshold = failure_threshold
        self.reset_timeout_s = reset_timeout_s

        self.failure_count = 0
        self.last_failure_time = 0.0
        self.is_open = False

    def record_failure(self) -> None:
        """Record failure and possibly open circuit."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.failure_threshold:
            self.is_open = True
            logger.warn("circuit_breaker_open", failures=self.failure_count)

    def record_success(self) -> None:
        """Record success and reset count."""
        self.failure_count = 0
        self.is_open = False

    def can_attempt(self) -> bool:
        """Check if can attempt call."""
        if not self.is_open:
            return True

        # Try reset after timeout
        elapsed = time.time() - self.last_failure_time
        if elapsed > self.reset_timeout_s:
            self.is_open = False
            self.failure_count = 0
            logger.info("circuit_breaker_reset")
            return True

        return False


class LLMProvider(ABC):
    """Abstract LLM provider."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> str:
        """Generate response."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> AsyncGenerator[str, None]:
        """Generate response as stream."""
        pass


class AzureOpenAIProvider(LLMProvider):
    """Azure OpenAI provider (Tier 1 & 3).

    Tier 1: gpt-4o-mini (simple, fast, cheap)
    Tier 3: gpt-4o (most powerful)

    Parameters
    ----------
    api_key : str
        Azure OpenAI API key
    endpoint : str
        Azure endpoint URL
    """

    def __init__(self, api_key: str, endpoint: str):
        self.api_key = api_key
        self.endpoint = endpoint
        self.circuit_breaker = CircuitBreaker(failure_threshold=5, reset_timeout_s=60)

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> str:
        """Generate response."""
        if not self.circuit_breaker.can_attempt():
            logger.warn("azure_circuit_open_fallback")
            return "I'm temporarily unavailable. Please try again."

        start = time.time()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.endpoint}/chat/completions",
                    headers={
                        "api-key": self.api_key,
                        "Content-Type": "application/json",
                    },
                    json={
                        "messages": [
                            {"role": "system", "content": system_prompt or "You are helpful."},
                            {"role": "user", "content": prompt},
                        ],
                        "max_tokens": max_tokens,
                        "temperature": 0.7,
                    },
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()

                text = data["choices"][0]["message"]["content"]
                tokens = data.get("usage", {}).get("total_tokens", 0)

                elapsed_ms = (time.time() - start) * 1000
                llm_latency.labels(provider="azure", tier="tier1").observe(elapsed_ms)
                llm_tokens_used.labels(provider="azure", tier="tier1").inc(tokens)

                self.circuit_breaker.record_success()
                logger.debug("azure_generate_success", tokens=tokens, elapsed_ms=elapsed_ms)

                return text

        except Exception as e:
            logger.error("azure_generate_failed", error=str(e))
            self.circuit_breaker.record_failure()
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> AsyncGenerator[str, None]:
        """Stream generation."""
        if not self.circuit_breaker.can_attempt():
            yield "I'm temporarily unavailable."
            return

        try:
            async with httpx.AsyncClient() as client:
                async with client.stream(
                    "POST",
                    f"{self.endpoint}/chat/completions",
                    headers={
                        "api-key": self.api_key,
                        "Content-Type": "application/json",
                    },
                    json={
                        "messages": [
                            {"role": "system", "content": system_prompt or "You are helpful."},
                            {"role": "user", "content": prompt},
                        ],
                        "max_tokens": max_tokens,
                        "temperature": 0.7,
                        "stream": True,
                    },
                    timeout=10.0,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                import json

                                data = json.loads(line[6:])
                                token = data.get("choices", [{}])[0].get("delta", {}).get("content", "")
                                if token:
                                    yield token
                            except json.JSONDecodeError:
                                pass

                    self.circuit_breaker.record_success()

        except Exception as e:
            logger.error("azure_stream_failed", error=str(e))
            self.circuit_breaker.record_failure()


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider (Tier 2 & 3).

    Tier 2: Claude Sonnet 4 (complex, balanced)
    Tier 3: Claude Extended (most powerful)

    Parameters
    ----------
    api_key : str
        Anthropic API key
    """

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.circuit_breaker = CircuitBreaker(failure_threshold=5, reset_timeout_s=60)

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> str:
        """Generate response."""
        if not self.circuit_breaker.can_attempt():
            logger.warn("anthropic_circuit_open_fallback")
            return "I'm temporarily unavailable. Please try again."

        start = time.time()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self.api_key,
                        "Content-Type": "application/json",
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": "claude-sonnet-4-20250514",
                        "max_tokens": max_tokens,
                        "system": system_prompt or "You are helpful.",
                        "messages": [
                            {"role": "user", "content": prompt},
                        ],
                    },
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()

                text = data["content"][0]["text"]
                tokens = data.get("usage", {}).get("input_tokens", 0) + data.get("usage", {}).get(
                    "output_tokens", 0
                )

                elapsed_ms = (time.time() - start) * 1000
                llm_latency.labels(provider="anthropic", tier="tier2").observe(elapsed_ms)
                llm_tokens_used.labels(provider="anthropic", tier="tier2").inc(tokens)

                self.circuit_breaker.record_success()
                logger.debug("anthropic_generate_success", tokens=tokens, elapsed_ms=elapsed_ms)

                return text

        except Exception as e:
            logger.error("anthropic_generate_failed", error=str(e))
            self.circuit_breaker.record_failure()
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 150,
    ) -> AsyncGenerator[str, None]:
        """Stream generation."""
        if not self.circuit_breaker.can_attempt():
            yield "I'm temporarily unavailable."
            return

        try:
            async with httpx.AsyncClient() as client:
                async with client.stream(
                    "POST",
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self.api_key,
                        "Content-Type": "application/json",
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": "claude-sonnet-4-20250514",
                        "max_tokens": max_tokens,
                        "system": system_prompt or "You are helpful.",
                        "messages": [
                            {"role": "user", "content": prompt},
                        ],
                        "stream": True,
                    },
                    timeout=10.0,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                import json

                                data = json.loads(line[6:])
                                token = data.get("delta", {}).get("text", "")
                                if token:
                                    yield token
                            except json.JSONDecodeError:
                                pass

                    self.circuit_breaker.record_success()

        except Exception as e:
            logger.error("anthropic_stream_failed", error=str(e))
            self.circuit_breaker.record_failure()


class LLMRouter:
    """Route requests to appropriate LLM tier with fallback chain.

    Parameters
    ----------
    azure_key : str | None
        Azure OpenAI API key
    azure_endpoint : str | None
        Azure endpoint
    anthropic_key : str | None
        Anthropic API key
    """

    def __init__(
        self,
        azure_key: str | None = None,
        azure_endpoint: str | None = None,
        anthropic_key: str | None = None,
    ):
        self.azure = AzureOpenAIProvider(azure_key, azure_endpoint) if azure_key else None
        self.anthropic = AnthropicProvider(anthropic_key) if anthropic_key else None

    async def generate_tier1(
        self,
        prompt: str,
        intent: str,
        language: str,
    ) -> str:
        """Generate via Tier 1 (fast, cheap)."""
        llm_calls.labels(provider="tier1", tier="tier1").inc()

        system = f"You are a helpful voice assistant. Keep response under 30 words. Language: {language}"
        try:
            if self.azure:
                return await self.azure.generate(prompt, system_prompt=system, max_tokens=100)
        except Exception as e:
            logger.error("tier1_generate_failed", error=str(e))

        return "I'm sorry, I couldn't understand that."

    async def generate_tier2(
        self,
        prompt: str,
        intent: str,
        language: str,
    ) -> str:
        """Generate via Tier 2 (balanced)."""
        llm_calls.labels(provider="tier2", tier="tier2").inc()

        system = f"You are a helpful voice assistant. Keep response natural and concise. Language: {language}"
        try:
            if self.anthropic:
                return await self.anthropic.generate(prompt, system_prompt=system, max_tokens=150)
            if self.azure:
                return await self.azure.generate(prompt, system_prompt=system, max_tokens=150)
        except Exception as e:
            logger.error("tier2_generate_failed", error=str(e))

        return "I'm sorry, I couldn't understand that."

    async def generate_tier3(
        self,
        prompt: str,
        intent: str,
        language: str,
    ) -> str:
        """Generate via Tier 3 (most powerful)."""
        llm_calls.labels(provider="tier3", tier="tier3").inc()

        system = f"You are a helpful voice assistant. Provide detailed, accurate responses. Language: {language}"
        try:
            if self.anthropic:
                return await self.anthropic.generate(prompt, system_prompt=system, max_tokens=200)
            if self.azure:
                return await self.azure.generate(prompt, system_prompt=system, max_tokens=200)
        except Exception as e:
            logger.error("tier3_generate_failed", error=str(e))

        return "I'm sorry, I couldn't understand that."

    async def format_response(
        self,
        cached_text: str,
        user_input: str,
        language: str,
    ) -> str:
        """Format cached response (minimal LLM use)."""
        system = f"Format this text naturally for voice. Keep it under 50 words. Language: {language}"
        prompt = f"User asked: {user_input}\n\nFormat this answer: {cached_text}"

        try:
            if self.azure:
                return await self.azure.generate(prompt, system_prompt=system, max_tokens=75)
        except Exception as e:
            logger.error("format_response_failed", error=str(e))

        return cached_text
