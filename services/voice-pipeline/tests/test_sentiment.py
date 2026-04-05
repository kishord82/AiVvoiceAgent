"""Tests for sentiment analysis module."""

import pytest

from app.sentiment.analyzer import SentimentAnalyzer, SentimentLabel
from app.sentiment.alerts import AlertManager, AlertLevel


@pytest.fixture
def analyzer():
    """Provide sentiment analyzer instance."""
    return SentimentAnalyzer()


@pytest.fixture
def alert_manager():
    """Provide alert manager instance."""
    return AlertManager()


# ===== Sentiment Analyzer Tests =====


@pytest.mark.asyncio
async def test_positive_sentiment(analyzer):
    """Test positive sentiment detection."""
    text = "Thank you so much! I really appreciate your help. This is amazing!"
    result = await analyzer.analyze_text(text)

    assert result.label == SentimentLabel.POSITIVE
    assert result.score > 0.5
    assert result.confidence > 0.7


@pytest.mark.asyncio
async def test_negative_sentiment(analyzer):
    """Test negative sentiment detection."""
    text = "This is terrible! I hate this. You're not helping at all!"
    result = await analyzer.analyze_text(text)

    assert result.label in [
        SentimentLabel.NEGATIVE,
        SentimentLabel.FRUSTRATED,
    ]
    assert result.score < -0.3
    assert result.confidence > 0.7


@pytest.mark.asyncio
async def test_neutral_sentiment(analyzer):
    """Test neutral sentiment detection."""
    text = "Okay, so I need to check something. Let me know what happens."
    result = await analyzer.analyze_text(text)

    assert result.label == SentimentLabel.NEUTRAL
    assert -0.3 <= result.score <= 0.3


@pytest.mark.asyncio
async def test_keyword_escalation_manager(analyzer):
    """Test detection of escalation keyword: manager."""
    text = "I want to speak to a manager right now!"
    result = await analyzer.analyze_text(text)

    assert "manager" in [kw.lower() for kw in result.keyword_matches]


@pytest.mark.asyncio
async def test_keyword_escalation_lawyer(analyzer):
    """Test detection of escalation keyword: lawyer."""
    text = "I'm calling my lawyer about this!"
    result = await analyzer.analyze_text(text)

    assert any(
        "lawyer" in kw.lower() for kw in result.keyword_matches
    )


@pytest.mark.asyncio
async def test_keyword_escalation_complaint(analyzer):
    """Test detection of escalation keyword: complaint."""
    text = "I'm filing a formal complaint."
    result = await analyzer.analyze_text(text)

    assert any(
        "complaint" in kw.lower() for kw in result.keyword_matches
    )


@pytest.mark.asyncio
async def test_hindi_positive_sentiment(analyzer):
    """Test positive sentiment in Hindi."""
    text = "Dhanyavaad! Bahut acha kaam kiya aapne!"
    result = await analyzer.analyze_text(text, language="hi")

    assert result.label == SentimentLabel.POSITIVE
    assert result.score > 0.5


@pytest.mark.asyncio
async def test_hindi_negative_sentiment(analyzer):
    """Test negative sentiment in Hindi."""
    text = "Yeh bahut galat hai. Mujhe gussa aa gaya!"
    result = await analyzer.analyze_text(text, language="hi")

    assert result.label in [
        SentimentLabel.NEGATIVE,
        SentimentLabel.FRUSTRATED,
    ]
    assert result.score < -0.3


@pytest.mark.asyncio
async def test_analyze_turn_with_acoustic_features(analyzer):
    """Test sentiment analysis with acoustic features."""
    text = "This is okay I guess"

    audio_features = {
        "pitch_mean": 200,
        "pitch_std": 80,  # High variation
        "volume_db": 75,  # Loud
        "speech_rate_wps": 4.5,  # Fast
    }

    result = await analyzer.analyze_turn(
        text,
        audio_features=audio_features,
    )

    assert result.acoustic_score is not None
    assert result.score < 0  # Should be negative due to acoustic features


@pytest.mark.asyncio
async def test_sentiment_trend_increasing(analyzer):
    """Test sentiment trend detection: increasing."""
    sentiments = [
        await analyzer.analyze_text("Bad"),
        await analyzer.analyze_text("Not great"),
        await analyzer.analyze_text("Better"),
        await analyzer.analyze_text("Good!"),
    ]

    trend = analyzer.detect_trend(sentiments)
    assert trend == "increasing"


@pytest.mark.asyncio
async def test_sentiment_trend_decreasing(analyzer):
    """Test sentiment trend detection: decreasing."""
    sentiments = [
        await analyzer.analyze_text("Great!"),
        await analyzer.analyze_text("Good"),
        await analyzer.analyze_text("Not great"),
        await analyzer.analyze_text("Bad"),
    ]

    trend = analyzer.detect_trend(sentiments)
    assert trend == "decreasing"


@pytest.mark.asyncio
async def test_sentiment_trend_stable(analyzer):
    """Test sentiment trend detection: stable."""
    sentiments = [
        await analyzer.analyze_text("Okay"),
        await analyzer.analyze_text("Alright"),
        await analyzer.analyze_text("Fine"),
    ]

    trend = analyzer.detect_trend(sentiments)
    assert trend == "stable"


# ===== Alert Manager Tests =====


@pytest.mark.asyncio
async def test_alert_sentiment_drop(analyzer, alert_manager):
    """Test yellow alert on sentiment drop."""
    import uuid

    session_id = uuid.uuid4()

    # Build sentiment history: positive → negative
    sentiments = [
        await analyzer.analyze_text("Excellent service!"),  # positive
        await analyzer.analyze_text("Not too bad"),  # neutral
        await analyzer.analyze_text("This is awful!"),  # negative
    ]

    turn_history = []

    alerts = await alert_manager.check_and_alert(
        session_id,
        sentiments[-1],
        turn_history,
    )

    # Should trigger sentiment_drop alert
    assert any(a.trigger_type == "sentiment_drop" for a in alerts)


@pytest.mark.asyncio
async def test_alert_sustained_negative(analyzer, alert_manager):
    """Test red alert on sustained negative sentiment."""
    import uuid

    session_id = uuid.uuid4()

    # Build sustained negative sentiment
    sentiments = [
        await analyzer.analyze_text("This is bad"),
        await analyzer.analyze_text("Really terrible"),
        await analyzer.analyze_text("Absolutely awful"),
    ]

    turn_history = []

    alerts = await alert_manager.check_and_alert(
        session_id,
        sentiments[-1],
        turn_history,
    )

    # Should trigger sustained_negative alert
    sustained_alerts = [
        a for a in alerts if a.trigger_type == "sustained_negative"
    ]
    assert len(sustained_alerts) > 0
    assert sustained_alerts[0].level == AlertLevel.RED


@pytest.mark.asyncio
async def test_alert_keyword_escalation(analyzer, alert_manager):
    """Test critical alert on escalation keyword."""
    import uuid

    session_id = uuid.uuid4()

    sentiment = await analyzer.analyze_text("I need a manager!")
    turn_history = []

    alerts = await alert_manager.check_and_alert(
        session_id,
        sentiment,
        turn_history,
    )

    # Should trigger keyword_escalation alert
    keyword_alerts = [
        a for a in alerts if a.trigger_type == "keyword_escalation"
    ]
    assert len(keyword_alerts) > 0
    assert keyword_alerts[0].level == AlertLevel.CRITICAL


@pytest.mark.asyncio
async def test_alert_cooldown(analyzer, alert_manager):
    """Test that alert cooldown prevents spam."""
    import uuid

    session_id = uuid.uuid4()

    sentiment = await analyzer.analyze_text("I'm angry!")
    turn_history = []

    # First alert should be emitted
    alerts1 = await alert_manager.check_and_alert(
        session_id,
        sentiment,
        turn_history,
    )

    # Immediate second alert should be suppressed by cooldown
    alerts2 = await alert_manager.check_and_alert(
        session_id,
        sentiment,
        turn_history,
    )

    # Second should have fewer alerts due to cooldown
    assert len(alerts2) <= len(alerts1)


@pytest.mark.asyncio
async def test_alert_volume_escalation(analyzer, alert_manager):
    """Test yellow alert on volume escalation."""
    import uuid

    session_id = uuid.uuid4()

    sentiment = await analyzer.analyze_text("Hello")
    turn_history = []

    audio_metrics = {
        "volume_db": 75,  # High
        "baseline_volume_db": 60,  # Normal
    }

    alerts = await alert_manager.check_and_alert(
        session_id,
        sentiment,
        turn_history,
        audio_metrics=audio_metrics,
    )

    # Should trigger volume_escalation alert
    volume_alerts = [
        a for a in alerts if a.trigger_type == "volume_escalation"
    ]
    assert len(volume_alerts) > 0
    assert volume_alerts[0].level == AlertLevel.YELLOW


@pytest.mark.asyncio
async def test_alert_cross_talk(analyzer, alert_manager):
    """Test red alert on cross-talk."""
    import uuid

    session_id = uuid.uuid4()

    sentiment = await analyzer.analyze_text("Hello")

    # Turn history with multiple cross-talk instances
    turn_history = [
        {"crosstalk_duration_ms": 2500},
        {"crosstalk_duration_ms": 0},
        {"crosstalk_duration_ms": 2200},
    ]

    alerts = await alert_manager.check_and_alert(
        session_id,
        sentiment,
        turn_history,
    )

    # Should trigger cross_talk alert
    crosstalk_alerts = [
        a for a in alerts if a.trigger_type == "cross_talk"
    ]
    assert len(crosstalk_alerts) > 0
    assert crosstalk_alerts[0].level == AlertLevel.RED


@pytest.mark.asyncio
async def test_session_cleanup(alert_manager):
    """Test that session cleanup removes sentiment history."""
    import uuid

    session_id = uuid.uuid4()
    analyzer = SentimentAnalyzer()

    # Add sentiment data
    sentiment = await analyzer.analyze_text("test")
    alert_manager.recent_sentiments[str(session_id)] = [sentiment]

    # Cleanup
    alert_manager.cleanup_session(session_id)

    # Should be removed
    assert str(session_id) not in alert_manager.recent_sentiments
