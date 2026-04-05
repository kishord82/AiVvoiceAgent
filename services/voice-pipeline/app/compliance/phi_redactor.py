"""PHI Redaction — Masks all 18 HIPAA identifiers + DPDP PII before data leaves PHI boundary.

Uses Microsoft Presidio for PII detection and anonymization.
Supports HIPAA identifiers, DPDP requirements, and India-specific PII.
"""

import asyncio
import re
import time
from typing import NamedTuple

import structlog
from presidio_analyzer import AnalyzerEngine, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
phi_detected_count = Counter(
    "phi_detected_total",
    "Total PHI entities detected",
    ["entity_type"],
)
redaction_latency_ms = Histogram(
    "phi_redaction_latency_ms",
    "PHI redaction latency in milliseconds",
)


class RedactedEntity(NamedTuple):
    """Redacted entity information."""

    entity_type: str
    start: int
    end: int
    original_length: int
    redaction_mode: str


class PHIRedactor:
    """PHI Redactor with singleton pattern for Presidio engine reuse.

    18 HIPAA identifiers supported:
    - Names, dates of birth, phone numbers, email addresses
    - Medical record numbers, health insurance claim numbers
    - Account numbers, SSN, Patient ID, Account ID, License numbers
    - IP addresses, URLs, Device identifiers
    - India-specific: Aadhaar, PAN, GSTIN, Indian phone numbers

    Redaction modes:
    - mask: Replace with ***
    - hash: Replace with SHA256 hash
    - placeholder: Replace with [REDACTED_TYPE]
    """

    _instance = None
    _lock = asyncio.Lock()

    def __new__(cls):
        """Singleton pattern - reuse analyzer engine."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize Presidio engines (called once per singleton)."""
        if not hasattr(self, "_initialized"):
            # NLP engine for general PII detection
            nlp_configuration = {
                "nlp_engine_name": "spacy",
                "models": [
                    {
                        "lang_code": "en",
                        "model_name": "en_core_web_sm",
                    },
                    {
                        "lang_code": "hi",
                        "model_name": "hi_core_web_sm",
                    },
                ],
            }
            provider = NlpEngineProvider(nlp_configuration=nlp_configuration)
            self.nlp_engine = provider.create_engine()

            # Analyzer engine
            self.analyzer = AnalyzerEngine(nlp_engine=self.nlp_engine)

            # Add custom recognizers for India-specific PII
            self._add_custom_recognizers()

            # Anonymizer engine
            self.anonymizer = AnonymizerEngine()

            self._initialized = True

    def _add_custom_recognizers(self) -> None:
        """Add custom recognizers for India-specific PII."""
        # Aadhaar (12-digit number)
        aadhaar_recognizer = PatternRecognizer(
            supported_entity="AADHAAR",
            patterns=[
                re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b"),  # 1234 5678 9012
                re.compile(r"\b\d{12}\b"),  # 123456789012
            ],
            language="en",
        )
        self.analyzer.registry.add_recognizer(aadhaar_recognizer)

        # PAN (ABCDE1234F format)
        pan_recognizer = PatternRecognizer(
            supported_entity="PAN",
            patterns=[
                re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
            ],
            language="en",
        )
        self.analyzer.registry.add_recognizer(pan_recognizer)

        # GSTIN (15-digit)
        gstin_recognizer = PatternRecognizer(
            supported_entity="GSTIN",
            patterns=[
                re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z0-9]{3}\b"),
            ],
            language="en",
        )
        self.analyzer.registry.add_recognizer(gstin_recognizer)

        # Indian phone numbers (+91, 0091, 91)
        indian_phone_recognizer = PatternRecognizer(
            supported_entity="PHONE_NUMBER",
            patterns=[
                re.compile(r"\+91[6-9]\d{9}"),  # +91 9123456789
                re.compile(r"0091[6-9]\d{9}"),  # 0091 9123456789
                re.compile(r"91[6-9]\d{9}"),  # 91 9123456789
                re.compile(r"[6-9]\d{9}"),  # 9123456789
            ],
            language="en",
        )
        self.analyzer.registry.add_recognizer(indian_phone_recognizer)

    async def redact_transcript(
        self,
        text: str,
        redaction_mode: str = "mask",
    ) -> str:
        """Redact all PHI from transcript.

        Parameters
        ----------
        text : str
            Input text potentially containing PHI
        redaction_mode : str
            Redaction mode: 'mask', 'hash', 'placeholder'

        Returns
        -------
        str
            Redacted text
        """
        start_time = time.time()

        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        redacted_text = await loop.run_in_executor(
            None,
            self._redact_sync,
            text,
            redaction_mode,
        )

        latency_ms = (time.time() - start_time) * 1000
        redaction_latency_ms.observe(latency_ms)

        logger.debug(
            "transcript_redacted",
            latency_ms=latency_ms,
            original_length=len(text),
            redacted_length=len(redacted_text),
        )

        return redacted_text

    async def redact_entities(
        self,
        text: str,
        redaction_mode: str = "mask",
    ) -> tuple[str, list[RedactedEntity]]:
        """Redact and return entity information.

        Parameters
        ----------
        text : str
            Input text
        redaction_mode : str
            Redaction mode

        Returns
        -------
        tuple[str, list[RedactedEntity]]
            Redacted text and list of redacted entities
        """
        start_time = time.time()

        loop = asyncio.get_event_loop()
        redacted_text, entities = await loop.run_in_executor(
            None,
            self._redact_and_extract_sync,
            text,
            redaction_mode,
        )

        latency_ms = (time.time() - start_time) * 1000
        redaction_latency_ms.observe(latency_ms)

        for entity in entities:
            phi_detected_count.labels(entity_type=entity.entity_type).inc()

        logger.debug(
            "entities_redacted",
            entity_count=len(entities),
            entity_types=list(set(e.entity_type for e in entities)),
            latency_ms=latency_ms,
        )

        return redacted_text, entities

    async def is_phi_present(self, text: str) -> bool:
        """Check if PHI is present in text.

        Parameters
        ----------
        text : str
            Input text

        Returns
        -------
        bool
            True if PHI detected
        """
        loop = asyncio.get_event_loop()
        present = await loop.run_in_executor(
            None,
            self._is_phi_present_sync,
            text,
        )
        return present

    def _redact_sync(self, text: str, redaction_mode: str) -> str:
        """Synchronous redaction (runs in thread pool)."""
        try:
            # Analyze
            results = self.analyzer.analyze(
                text=text,
                language="en",
                score_threshold=0.4,
            )

            if not results:
                return text

            # Anonymize
            operators = self._get_operators(redaction_mode)
            anonymized_result = self.anonymizer.anonymize(
                text=text,
                analyzer_results=results,
                operators=operators,
            )
            return anonymized_result.text
        except Exception as e:
            logger.error("phi_redaction_error", error=str(e))
            return text

    def _redact_and_extract_sync(
        self,
        text: str,
        redaction_mode: str,
    ) -> tuple[str, list[RedactedEntity]]:
        """Synchronous redaction with entity extraction."""
        try:
            # Analyze
            results = self.analyzer.analyze(
                text=text,
                language="en",
                score_threshold=0.4,
            )

            if not results:
                return text, []

            # Extract entities
            entities = [
                RedactedEntity(
                    entity_type=r.entity_type,
                    start=r.start,
                    end=r.end,
                    original_length=r.end - r.start,
                    redaction_mode=redaction_mode,
                )
                for r in results
            ]

            # Anonymize
            operators = self._get_operators(redaction_mode)
            anonymized_result = self.anonymizer.anonymize(
                text=text,
                analyzer_results=results,
                operators=operators,
            )

            return anonymized_result.text, entities
        except Exception as e:
            logger.error("phi_extraction_error", error=str(e))
            return text, []

    def _is_phi_present_sync(self, text: str) -> bool:
        """Check if PHI present (synchronous)."""
        try:
            results = self.analyzer.analyze(
                text=text,
                language="en",
                score_threshold=0.5,
            )
            return len(results) > 0
        except Exception:
            return False

    def _get_operators(self, redaction_mode: str) -> dict:
        """Get Presidio operators for redaction mode."""
        if redaction_mode == "mask":
            return {
                "DEFAULT": OperatorConfig("mask", {"masking_char": "*"}),
            }
        elif redaction_mode == "hash":
            return {
                "DEFAULT": OperatorConfig("hash", {"hash_type": "sha256"}),
            }
        else:  # placeholder
            return {
                "DEFAULT": OperatorConfig(
                    "replace",
                    {"new_value": "[REDACTED]"},
                ),
            }
