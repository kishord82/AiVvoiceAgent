"""Intent classifier with rule-based patterns and entity extraction."""

import re
from dataclasses import dataclass, field
from typing import Literal

import structlog
from prometheus_client import Counter

logger = structlog.get_logger()

# Metrics
intent_classifications = Counter(
    "intent_classifications_total",
    "Total intent classifications",
    ["intent"],
)


@dataclass
class IntentResult:
    """Intent classification result."""

    intent: str
    confidence: float  # 0.0-1.0
    entities: dict = field(default_factory=dict)
    language: str = "en"


class IntentClassifier:
    """Rule-based intent classifier with entity extraction.

    Supports high-frequency intents:
    - hours, directions, booking, cancel, reschedule
    - provider_availability, department_routing, billing, refill, emergency

    Entity extraction:
    - date, time, provider_name, department, phone
    """

    def __init__(self):
        # Hindi + English patterns
        self.patterns = {
            "hours": {
                "en": [
                    r"what are (your|the) hours",
                    r"when (are you|do you)|open",
                    r"working hours",
                    r"timings",
                ],
                "hi": [
                    r"aap.*kab.*khule ho",
                    r"kya hours hain",
                    r"timing.*kya hai",
                    r"kab.*kaam karte ho",
                ],
            },
            "directions": {
                "en": [
                    r"where (are you|is)",
                    r"address",
                    r"how.*get.*there",
                    r"location",
                ],
                "hi": [
                    r"aap kahan ho",
                    r"address.*kya hai",
                    r"location.*batao",
                    r"kahin se jaun",
                ],
            },
            "booking": {
                "en": [
                    r"book.*appointment",
                    r"make.*reservation",
                    r"schedule.*visit",
                    r"can i book",
                ],
                "hi": [
                    r"appointment.*leni hai",
                    r"booking.*kar sakta hun",
                    r"milna.*chahta hun",
                    r"time.*allocate.*karo",
                ],
            },
            "cancel": {
                "en": [
                    r"cancel.*appointment",
                    r"cancel.*booking",
                    r"cancel.*reservation",
                ],
                "hi": [
                    r"cancel.*karna hai",
                    r"appointment.*cancel",
                    r"booking.*cancel",
                ],
            },
            "reschedule": {
                "en": [
                    r"reschedule",
                    r"change.*appointment",
                    r"reschedule.*appointment",
                    r"move.*appointment",
                ],
                "hi": [
                    r"reschedule.*karna hai",
                    r"appointment.*change",
                    r"time.*badal.*do",
                ],
            },
            "provider_availability": {
                "en": [
                    r"is.*available",
                    r"when.*available",
                    r"availability",
                    r"next.*slot",
                ],
                "hi": [
                    r"available.*hai",
                    r"kab available ho",
                    r"slot.*kab ho",
                    r"mil.*sakta hai",
                ],
            },
            "department_routing": {
                "en": [
                    r"which department",
                    r"department for",
                    r"connect.*to",
                    r"transfer.*to",
                ],
                "hi": [
                    r"konsa department",
                    r"department.*transfer",
                    r"kisko connect.*karo",
                ],
            },
            "billing": {
                "en": [
                    r"bill",
                    r"cost",
                    r"charges",
                    r"payment",
                    r"invoice",
                ],
                "hi": [
                    r"bill.*kya hai",
                    r"cost.*kitna",
                    r"charges.*batao",
                    r"payment",
                ],
            },
            "refill": {
                "en": [
                    r"refill",
                    r"prescription",
                    r"medication",
                    r"medicine.*refill",
                ],
                "hi": [
                    r"refill.*karna hai",
                    r"medicine.*refill",
                    r"prescription.*batao",
                ],
            },
            "emergency": {
                "en": [
                    r"emergency",
                    r"urgent",
                    r"immediate.*help",
                    r"911",
                ],
                "hi": [
                    r"emergency",
                    r"urgent",
                    r"jaroori",
                    r"turant help",
                ],
            },
        }

        # Entity extraction patterns
        self.entity_patterns = {
            "date": r"\b(today|tomorrow|next.*(?:week|monday|tuesday|wednesday|thursday|friday)|on\s+\d{1,2}/\d{1,2})\b",
            "time": r"\b(\d{1,2}:\d{2}|noon|afternoon|morning|evening|night)\b",
            "phone": r"\b(\d{3}[-.]?\d{3}[-.]?\d{4})\b",
            "provider_name": r"dr\.?\s+(\w+)|doctor\s+(\w+)",
            "department": r"(?:cardiology|neurology|orthopedics|general|pediatrics|oncology|emergency|icu)",
        }

    def classify(
        self,
        user_input: str,
        language: Literal["en", "hi"] = "en",
    ) -> IntentResult:
        """Classify intent from user input.

        Parameters
        ----------
        user_input : str
            User's spoken input
        language : Literal["en", "hi"]
            Language code

        Returns
        -------
        IntentResult
            Classified intent with confidence and entities
        """
        user_input_lower = user_input.lower()

        best_intent = None
        best_confidence = 0.0

        # Score all patterns
        for intent, patterns_by_lang in self.patterns.items():
            lang_patterns = patterns_by_lang.get(language, [])

            for pattern in lang_patterns:
                if re.search(pattern, user_input_lower, re.IGNORECASE):
                    confidence = 0.9  # High confidence for keyword match
                    if confidence > best_confidence:
                        best_confidence = confidence
                        best_intent = intent
                    break

        # If no pattern matched, lower confidence
        if not best_intent:
            best_intent = "general_inquiry"
            best_confidence = 0.3

        # Extract entities
        entities = self._extract_entities(user_input_lower)

        intent_classifications.labels(intent=best_intent).inc()

        logger.debug(
            "intent_classified",
            intent=best_intent,
            confidence=best_confidence,
            language=language,
        )

        return IntentResult(
            intent=best_intent,
            confidence=best_confidence,
            entities=entities,
            language=language,
        )

    def _extract_entities(self, text: str) -> dict:
        """Extract entities from text.

        Parameters
        ----------
        text : str
            Input text

        Returns
        -------
        dict
            Extracted entities
        """
        entities = {}

        # Extract each entity type
        for entity_type, pattern in self.entity_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                entities[entity_type] = match.group(0)

        return entities
