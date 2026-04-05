"""Sentiment Analysis — Real-time emotion detection and supervisor alerts."""

from app.sentiment.analyzer import (
    SentimentAnalyzer,
    SentimentResult,
    SentimentLabel,
)
from app.sentiment.alerts import AlertManager, Alert, AlertLevel

__all__ = [
    "SentimentAnalyzer",
    "SentimentResult",
    "SentimentLabel",
    "AlertManager",
    "Alert",
    "AlertLevel",
]
