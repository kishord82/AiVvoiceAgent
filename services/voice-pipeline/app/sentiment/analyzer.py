"""Real-time sentiment analysis — text NLP + acoustic features.

Dual-signal sentiment: keyword/pattern matching + acoustic features.
Runs async without impacting call latency.
"""

import asyncio
import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import structlog
from prometheus_client import Histogram

logger = structlog.get_logger()

# Metrics
sentiment_analysis_latency_ms = Histogram(
    "sentiment_analysis_latency_ms",
    "Sentiment analysis latency",
)


class SentimentLabel(str, Enum):
    """Sentiment labels."""

    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    FRUSTRATED = "frustrated"
    CONFUSED = "confused"


@dataclass
class SentimentResult:
    """Sentiment analysis result."""

    score: float  # -1.0 to 1.0
    label: SentimentLabel
    confidence: float  # 0.0-1.0
    keyword_matches: list[str] = None
    acoustic_score: Optional[float] = None
    trend: Optional[str] = None  # increasing, decreasing, stable


class SentimentAnalyzer:
    """Real-time sentiment analyzer with text + acoustic signals.

    Text analysis:
    - Keyword matching (fast, <30ms)
    - Pattern detection
    - Hindi sentiment patterns

    Acoustic analysis:
    - Pitch variation
    - Volume changes
    - Speech rate

    Keyword triggers:
    - "manager", "supervisor", "complaint", "lawyer" → immediate alert
    """

    def __init__(self):
        """Initialize sentiment analyzer."""
        self.sentiment_keywords = {
            "positive": {
                "en": [
                    r"\b(thank|thanks|appreciate|great|excellent|amazing|perfect|love|happy|glad|wonderful)\b",
                    r"\bthat.*sounds? good",
                    r"\b(yes|okay|alright)\b",
                ],
                "hi": [
                    r"\b(dhanyavaad|shukriya|badhiya|bahut acha|awesome|pyara|khushi|kushi)\b",
                    r"\b(haan|bilkul|theek hai)\b",
                ],
            },
            "negative": {
                "en": [
                    r"\b(hate|angry|upset|frustrated|terrible|awful|bad|worse|worst|problem|issue|wrong)\b",
                    r"\bdon't.*\w+",
                    r"\b(never|not)\s+\w+\s+(work|solve|help)",
                ],
                "hi": [
                    r"\b(gussa|naraz|bura|galat|mushkil|problem|pareshan|chinta|bikul nahi)\b",
                    r"\bkuch.*nahi.*ho.*raha",
                ],
            },
            "neutral": {
                "en": [
                    r"\b(okay|so|well|anyway|anyway|nothing|something|kind of)\b",
                    r"\b(need|want|think|know|see|just)\b",
                ],
                "hi": [
                    r"\b(theek|bas|chalo|kuch|koyi baat nahi|normal)\b",
                ],
            },
        }

        # Keywords that trigger escalation
        self.escalation_keywords = {
            "en": [
                r"\bmanager\b",
                r"\bsupervisor\b",
                r"\bcomplaint\b",
                r"\blawyer\b",
                r"\blegal\b",
                r"\btake.*legal",
                r"\bsue\b",
                r"\bsuing\b",
            ],
            "hi": [
                r"\bmanager\b",
                r"\bsupervisor\b",
                r"\bdikayat\b",
                r"\bvakil\b",
                r"\blegal\b",
                r"\badaalat\b",
                r"\bkacheri\b",
            ],
        }

    async def analyze_text(
        self,
        transcript: str,
        language: str = "en",
    ) -> SentimentResult:
        """Analyze sentiment from text transcript.

        Parameters
        ----------
        transcript : str
            Text to analyze
        language : str
            Language code: 'en', 'hi'

        Returns
        -------
        SentimentResult
            Sentiment analysis result
        """
        start_time = time.time()

        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._analyze_text_sync,
            transcript,
            language,
        )

        latency_ms = (time.time() - start_time) * 1000
        sentiment_analysis_latency_ms.observe(latency_ms)

        logger.debug(
            "text_sentiment_analyzed",
            sentiment=result.label,
            score=result.score,
            latency_ms=latency_ms,
        )

        return result

    async def analyze_turn(
        self,
        transcript: str,
        audio_features: Optional[dict] = None,
        language: str = "en",
    ) -> SentimentResult:
        """Analyze sentiment for conversation turn with optional acoustic features.

        Parameters
        ----------
        transcript : str
            Turn transcript
        audio_features : Optional[dict]
            Acoustic features: pitch_mean, pitch_std, volume_db, speech_rate_wps
        language : str
            Language code

        Returns
        -------
        SentimentResult
            Sentiment result with acoustic score if features provided
        """
        # Get text-based sentiment
        text_result = await self.analyze_text(transcript, language)

        # Analyze acoustic features if provided
        acoustic_score = None
        if audio_features:
            loop = asyncio.get_event_loop()
            acoustic_score = await loop.run_in_executor(
                None,
                self._analyze_acoustic_features_sync,
                audio_features,
            )

        # Combine scores if both available
        if acoustic_score is not None:
            combined_score = (text_result.score + acoustic_score) / 2
            combined_label = self._score_to_label(combined_score)

            return SentimentResult(
                score=combined_score,
                label=combined_label,
                confidence=min(text_result.confidence, 0.95),
                keyword_matches=text_result.keyword_matches,
                acoustic_score=acoustic_score,
            )

        return text_result

    def _analyze_text_sync(
        self,
        transcript: str,
        language: str,
    ) -> SentimentResult:
        """Synchronous text sentiment analysis."""
        transcript_lower = transcript.lower()

        # Check for escalation keywords first
        for pattern in self.escalation_keywords.get(language, []):
            if re.search(pattern, transcript_lower, re.IGNORECASE):
                return SentimentResult(
                    score=-0.9,
                    label=SentimentLabel.FRUSTRATED,
                    confidence=0.95,
                    keyword_matches=["escalation_keyword"],
                )

        # Score positive sentiment
        positive_matches = []
        positive_score = 0.0
        for pattern in self.sentiment_keywords["positive"].get(language, []):
            matches = re.findall(pattern, transcript_lower, re.IGNORECASE)
            if matches:
                positive_matches.extend(matches)
                positive_score += 0.3 * len(matches)

        # Score negative sentiment
        negative_matches = []
        negative_score = 0.0
        for pattern in self.sentiment_keywords["negative"].get(language, []):
            matches = re.findall(pattern, transcript_lower, re.IGNORECASE)
            if matches:
                negative_matches.extend(matches)
                negative_score -= 0.3 * len(matches)

        # Score neutral
        neutral_matches = []
        for pattern in self.sentiment_keywords["neutral"].get(language, []):
            matches = re.findall(pattern, transcript_lower, re.IGNORECASE)
            if matches:
                neutral_matches.extend(matches)

        # Compute final score
        if positive_score or negative_score:
            score = positive_score + negative_score
            score = max(-1.0, min(1.0, score))  # Clamp to [-1, 1]
        else:
            score = 0.0

        label = self._score_to_label(score)
        confidence = (
            min(
                0.95,
                0.5 + (abs(score) * 0.5),
            )
            if score != 0.0
            else 0.4
        )

        all_keywords = positive_matches + negative_matches + neutral_matches

        return SentimentResult(
            score=score,
            label=label,
            confidence=confidence,
            keyword_matches=list(set(all_keywords)),
        )

    def _analyze_acoustic_features_sync(
        self,
        audio_features: dict,
    ) -> float:
        """Analyze acoustic features.

        Features:
        - pitch_mean: Average pitch in Hz
        - pitch_std: Pitch variation (std dev)
        - volume_db: Average volume
        - speech_rate_wps: Words per second

        Parameters
        ----------
        audio_features : dict
            Acoustic features

        Returns
        -------
        float
            Score -1.0 to 1.0
        """
        score = 0.0

        # Pitch variation indicates emotion
        pitch_std = audio_features.get("pitch_std", 0)
        if pitch_std > 50:  # High variation → emotional
            score -= 0.2
        elif pitch_std > 30:
            score -= 0.1

        # Volume increase indicates frustration
        volume_db = audio_features.get("volume_db", 0)
        if volume_db > 70:  # Loud
            score -= 0.3
        elif volume_db > 60:
            score -= 0.1

        # Fast speech rate can indicate stress/frustration
        speech_rate = audio_features.get("speech_rate_wps", 2.5)
        if speech_rate > 4.0:  # >4 words/sec is fast
            score -= 0.15
        elif speech_rate < 1.5:  # <1.5 words/sec is very slow
            score -= 0.1

        return max(-1.0, min(1.0, score))

    @staticmethod
    def _score_to_label(score: float) -> SentimentLabel:
        """Convert numerical score to sentiment label.

        Parameters
        ----------
        score : float
            Score from -1.0 to 1.0

        Returns
        -------
        SentimentLabel
            Sentiment label
        """
        if score < -0.7:
            return SentimentLabel.FRUSTRATED
        elif score < -0.3:
            return SentimentLabel.NEGATIVE
        elif score < 0.3:
            return SentimentLabel.NEUTRAL
        elif score < 0.7:
            return SentimentLabel.POSITIVE
        else:
            return SentimentLabel.POSITIVE

    def detect_trend(
        self,
        turn_sentiments: list[SentimentResult],
        window_size: int = 3,
    ) -> str:
        """Detect sentiment trend over conversation turns.

        Parameters
        ----------
        turn_sentiments : list[SentimentResult]
            Sentiment results for recent turns
        window_size : int
            Number of recent turns to analyze

        Returns
        -------
        str
            Trend: 'increasing', 'decreasing', 'stable'
        """
        if len(turn_sentiments) < window_size:
            return "stable"

        recent = turn_sentiments[-window_size:]
        scores = [s.score for s in recent]

        # Check trend
        first_half_mean = sum(scores[: len(scores) // 2]) / (
            len(scores) // 2 or 1
        )
        second_half_mean = sum(scores[len(scores) // 2 :]) / (
            (len(scores) - len(scores) // 2) or 1
        )

        diff = second_half_mean - first_half_mean
        threshold = 0.2

        if diff > threshold:
            return "increasing"
        elif diff < -threshold:
            return "decreasing"
        else:
            return "stable"
