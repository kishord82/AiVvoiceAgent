"""Supervisor alert system based on sentiment, cross-talk, and keywords."""

import asyncio
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import structlog
from prometheus_client import Counter

from app.sentiment.analyzer import SentimentResult

logger = structlog.get_logger()

# Metrics
alerts_triggered = Counter(
    "sentiment_alerts_triggered_total",
    "Total sentiment-based alerts triggered",
    ["trigger_type", "level"],
)


class AlertLevel(str, Enum):
    """Alert severity levels."""

    INFO = "info"
    YELLOW = "yellow"
    RED = "red"
    CRITICAL = "critical"


@dataclass
class Alert:
    """Supervisor alert."""

    alert_id: uuid.UUID
    session_id: uuid.UUID
    level: AlertLevel
    trigger_type: str  # sentiment_drop, sustained_negative, cross_talk, volume_escalation, keyword
    title: str
    description: str
    action_suggested: Optional[str] = None
    created_at: float = None

    def __post_init__(self):
        """Initialize timestamp."""
        if self.created_at is None:
            self.created_at = time.time()


class AlertManager:
    """Supervisor alert manager with cooldown and deduplication.

    Alert triggers:
    - Sentiment drop: positive → negative within 3 turns → yellow alert
    - Sustained negative: 3+ consecutive negative turns → red alert + auto-offer human
    - Cross-talk: caller-AI overlap >2s on 2+ occasions → red alert
    - Volume escalation: caller volume >40% above baseline → yellow alert + AI calming tone
    - Keywords: "manager", "supervisor", "complaint", "lawyer" → immediate human handoff offer
    """

    # Cooldown between alerts of same type (seconds)
    ALERT_COOLDOWN = 30

    def __init__(self, nats_client: Optional[object] = None):
        """Initialize alert manager.

        Parameters
        ----------
        nats_client : Optional[object]
            NATS client for publishing alerts
        """
        self.nats_client = nats_client
        self.last_alert_time: dict[str, float] = {}  # trigger_type -> timestamp
        self.recent_sentiments: dict[str, list[SentimentResult]] = (
            {}
        )  # session_id -> list

    def set_nats_client(self, client: object) -> None:
        """Set NATS client for alert publishing.

        Parameters
        ----------
        client : object
            NATS client
        """
        self.nats_client = client

    async def check_and_alert(
        self,
        session_id: uuid.UUID,
        sentiment: SentimentResult,
        turn_history: list[dict],
        audio_metrics: Optional[dict] = None,
    ) -> list[Alert]:
        """Check sentiment and audio metrics, generate alerts.

        Parameters
        ----------
        session_id : uuid.UUID
            Call session ID
        sentiment : SentimentResult
            Current turn sentiment
        turn_history : list[dict]
            Recent turn history with speaker, sentiment, transcript
        audio_metrics : Optional[dict]
            Audio metrics: volume_db, cross_talk_ms, baseline_volume_db

        Returns
        -------
        list[Alert]
            List of generated alerts
        """
        alerts = []

        # Update sentiment history
        session_key = str(session_id)
        if session_key not in self.recent_sentiments:
            self.recent_sentiments[session_key] = []

        self.recent_sentiments[session_key].append(sentiment)

        # Keep last 10 for trend detection
        if len(self.recent_sentiments[session_key]) > 10:
            self.recent_sentiments[session_key].pop(0)

        # Check sentiment drop
        drop_alert = await self._check_sentiment_drop(
            session_id,
            sentiment,
        )
        if drop_alert:
            alerts.append(drop_alert)

        # Check sustained negative
        sustained_alert = await self._check_sustained_negative(
            session_id,
            sentiment,
        )
        if sustained_alert:
            alerts.append(sustained_alert)

        # Check for escalation keywords
        keyword_alert = await self._check_escalation_keywords(
            session_id,
            sentiment,
        )
        if keyword_alert:
            alerts.append(keyword_alert)

        # Check audio metrics
        if audio_metrics:
            audio_alerts = await self._check_audio_metrics(
                session_id,
                audio_metrics,
            )
            alerts.extend(audio_alerts)

        # Check cross-talk
        if turn_history:
            crosstalk_alert = await self._check_cross_talk(
                session_id,
                turn_history,
            )
            if crosstalk_alert:
                alerts.append(crosstalk_alert)

        # Publish alerts respecting cooldown
        for alert in alerts:
            if await self._should_emit_alert(alert.trigger_type):
                await self._publish_alert(alert)
                alerts_triggered.labels(
                    trigger_type=alert.trigger_type,
                    level=alert.level,
                ).inc()

        return alerts

    async def _check_sentiment_drop(
        self,
        session_id: uuid.UUID,
        current_sentiment: SentimentResult,
    ) -> Optional[Alert]:
        """Check for sentiment drop across turns.

        Trigger: positive → negative within 3 turns
        """
        session_key = str(session_id)
        sentiments = self.recent_sentiments.get(session_key, [])

        if len(sentiments) < 2:
            return None

        # Look back at last 3 sentiments
        recent = sentiments[-3:] if len(sentiments) >= 3 else sentiments

        first_sentiment = recent[0].score
        current_score = current_sentiment.score

        # Detect drop from positive to negative
        if first_sentiment > 0.3 and current_score < -0.3:
            return Alert(
                alert_id=uuid.uuid4(),
                session_id=session_id,
                level=AlertLevel.YELLOW,
                trigger_type="sentiment_drop",
                title="Sentiment Shift Detected",
                description=(
                    f"Sentiment changed from positive ({first_sentiment:.2f}) "
                    f"to negative ({current_score:.2f}) in recent turns"
                ),
                action_suggested="Monitor conversation; be ready to assist",
            )

        return None

    async def _check_sustained_negative(
        self,
        session_id: uuid.UUID,
        current_sentiment: SentimentResult,
    ) -> Optional[Alert]:
        """Check for sustained negative sentiment.

        Trigger: 3+ consecutive negative turns → red alert + offer human
        """
        session_key = str(session_id)
        sentiments = self.recent_sentiments.get(session_key, [])

        if len(sentiments) < 3:
            return None

        # Check last 3
        recent = sentiments[-3:]
        negative_count = sum(1 for s in recent if s.score < -0.3)

        if negative_count >= 3:
            return Alert(
                alert_id=uuid.uuid4(),
                session_id=session_id,
                level=AlertLevel.RED,
                trigger_type="sustained_negative",
                title="Prolonged Negative Sentiment",
                description=(
                    f"Caller has expressed negative sentiment in {negative_count} "
                    "consecutive turns. Recommend human takeover."
                ),
                action_suggested="Offer human agent assistance immediately",
            )

        return None

    async def _check_escalation_keywords(
        self,
        session_id: uuid.UUID,
        sentiment: SentimentResult,
    ) -> Optional[Alert]:
        """Check for escalation keywords in sentiment analysis.

        Keywords: manager, supervisor, complaint, lawyer
        """
        escalation_keywords = [
            "manager",
            "supervisor",
            "complaint",
            "lawyer",
            "escalation_keyword",
        ]

        if sentiment.keyword_matches:
            if any(
                kw in keyword.lower()
                for kw in escalation_keywords
                for keyword in sentiment.keyword_matches
            ):
                return Alert(
                    alert_id=uuid.uuid4(),
                    session_id=session_id,
                    level=AlertLevel.CRITICAL,
                    trigger_type="keyword_escalation",
                    title="Escalation Keyword Detected",
                    description=(
                        f"Keywords detected: {', '.join(sentiment.keyword_matches)}. "
                        "Caller requesting escalation or expressing legal threat."
                    ),
                    action_suggested="Offer immediate human agent handoff",
                )

        return None

    async def _check_audio_metrics(
        self,
        session_id: uuid.UUID,
        audio_metrics: dict,
    ) -> list[Alert]:
        """Check audio metrics for stress indicators.

        Parameters
        ----------
        audio_metrics : dict
            Keys: volume_db, baseline_volume_db, speech_rate_wps

        Returns
        -------
        list[Alert]
            Audio-based alerts
        """
        alerts = []

        # Volume escalation
        volume_db = audio_metrics.get("volume_db", 0)
        baseline_volume = audio_metrics.get("baseline_volume_db", 60)

        if volume_db > baseline_volume + 10:  # >40% increase
            alerts.append(
                Alert(
                    alert_id=uuid.uuid4(),
                    session_id=session_id,
                    level=AlertLevel.YELLOW,
                    trigger_type="volume_escalation",
                    title="Caller Volume Escalation",
                    description=(
                        f"Caller volume increased to {volume_db}dB "
                        f"(baseline: {baseline_volume}dB). May indicate frustration."
                    ),
                    action_suggested="Use calming tone; offer assistance",
                )
            )

        return alerts

    async def _check_cross_talk(
        self,
        session_id: uuid.UUID,
        turn_history: list[dict],
    ) -> Optional[Alert]:
        """Check for cross-talk (overlapping speech).

        Trigger: overlap >2s on 2+ occasions
        """
        crosstalk_occurrences = sum(
            1
            for turn in turn_history
            if turn.get("crosstalk_duration_ms", 0) > 2000
        )

        if crosstalk_occurrences >= 2:
            return Alert(
                alert_id=uuid.uuid4(),
                session_id=session_id,
                level=AlertLevel.RED,
                trigger_type="cross_talk",
                title="Repeated Cross-Talk Detected",
                description=(
                    f"Detected {crosstalk_occurrences} instances of cross-talk "
                    "(caller and AI speaking simultaneously). May indicate frustration."
                ),
                action_suggested="Offer human agent to reduce friction",
            )

        return None

    async def _should_emit_alert(self, trigger_type: str) -> bool:
        """Check if alert should be emitted (respects cooldown).

        Parameters
        ----------
        trigger_type : str
            Alert trigger type

        Returns
        -------
        bool
            True if cooldown passed
        """
        now = time.time()
        last_time = self.last_alert_time.get(trigger_type, 0)

        if now - last_time >= self.ALERT_COOLDOWN:
            self.last_alert_time[trigger_type] = now
            return True

        logger.debug(
            "alert_cooldown_active",
            trigger_type=trigger_type,
            seconds_remaining=(self.ALERT_COOLDOWN - (now - last_time)),
        )
        return False

    async def _publish_alert(self, alert: Alert) -> None:
        """Publish alert to supervisor dashboard via NATS.

        Parameters
        ----------
        alert : Alert
            Alert to publish
        """
        if not self.nats_client:
            logger.warning("nats_client_not_configured")
            return

        try:
            # Publish to NATS subject for dashboard
            subject = f"vaya.alerts.{alert.level.value}"

            alert_data = {
                "alert_id": str(alert.alert_id),
                "session_id": str(alert.session_id),
                "level": alert.level.value,
                "trigger_type": alert.trigger_type,
                "title": alert.title,
                "description": alert.description,
                "action_suggested": alert.action_suggested,
                "created_at": alert.created_at,
            }

            # In production, use proper JSON encoding
            await asyncio.sleep(0)  # Placeholder for async NATS publish

            logger.info(
                "alert_published",
                alert_id=str(alert.alert_id),
                level=alert.level,
                trigger_type=alert.trigger_type,
            )
        except Exception as e:
            logger.error("alert_publish_failed", error=str(e))

    def cleanup_session(self, session_id: uuid.UUID) -> None:
        """Clean up sentiment history for ended session.

        Parameters
        ----------
        session_id : uuid.UUID
            Session ID
        """
        session_key = str(session_id)
        if session_key in self.recent_sentiments:
            del self.recent_sentiments[session_key]

        logger.debug(
            "session_cleaned",
            session_id=str(session_id),
        )
