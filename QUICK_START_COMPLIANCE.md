# Quick Start — Compliance, Sentiment, Telephony

## 1-Minute Setup

### Install Dependencies (if not already)

```bash
pip install presidio-analyzer presidio-anonymizer httpx boto3
```

### Import Components

```python
from app.compliance import PHIRedactor, AuditLogger, ConsentManager, RecordingManager
from app.sentiment import SentimentAnalyzer, AlertManager
from app.telephony import TwilioAdapter, ExotelAdapter, SIPManager
```

### Initialize

```python
import asyncpg
import boto3

# Database
db_pool = await asyncpg.create_pool(
    "postgres://user:pass@localhost/vaya"
)

# S3/MinIO
s3_client = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="vaya_minio",
    aws_secret_access_key="vaya_minio_2026"
)

# Initialize all components
redactor = PHIRedactor()
audit_logger = AuditLogger(db_pool)
consent_manager = ConsentManager(db_pool)
recording_manager = RecordingManager(db_pool, s3_client, "vaya-recordings")
sentiment_analyzer = SentimentAnalyzer()
alert_manager = AlertManager()
twilio = TwilioAdapter("ACxxxx", "auth_token")
exotel = ExotelAdapter("api_key", "api_token", "sid")
sip_manager = SIPManager(twilio, exotel)
```

---

## Common Tasks

### Redact PHI

```python
# Mask mode
redacted = await redactor.redact_transcript(
    "My SSN is 123-45-6789",
    redaction_mode="mask"
)
# Output: "My SSN is ***"

# Extract entities
text, entities = await redactor.redact_entities(
    "Email: john@example.com, Phone: 555-1234"
)
for entity in entities:
    print(f"{entity.entity_type}: {entity.original_length} chars")

# Check for PHI
has_phi = await redactor.is_phi_present("Normal conversation here")
# Output: False
```

### Log Audit Events

```python
# Single event
event_id = await audit_logger.log_event(
    tenant_id=uuid_obj,
    actor_id=user_uuid,
    actor_type="supervisor",
    action="phi_accessed",
    resource_type="transcript",
    resource_id="call_123",
    reason="Escalation review"
)

# Batch events
event_ids = await audit_logger.batch_log(
    tenant_id=uuid_obj,
    events=[
        {
            "actor_id": uuid1, "actor_type": "ai",
            "action": "call_started", "resource_type": "call",
            "resource_id": "c1"
        },
        {
            "actor_id": uuid2, "actor_type": "ai",
            "action": "call_ended", "resource_type": "call",
            "resource_id": "c1"
        }
    ]
)

# Verify chain
verification = await audit_logger.verify_chain(
    tenant_id=uuid_obj,
    start_id=1,
    end_id=100
)
if not verification.is_valid:
    print(f"TAMPERING at row {verification.first_tampered_id}")
```

### Manage Consent

```python
# Record consent from IVR
await consent_manager.record_consent(
    tenant_id=uuid_obj,
    caller_phone="+919876543210",
    consent_type="recording",
    is_granted=True,
    method="voice"
)

# Check before action
has_consent = await consent_manager.check_consent(
    tenant_id=uuid_obj,
    caller_phone="+919876543210",
    consent_type="recording"
)

if not has_consent:
    # Don't record
    pass

# Get all consent statuses
status = await consent_manager.get_caller_consent_status(
    tenant_id=uuid_obj,
    caller_phone="+919876543210"
)
# Output: {
#   "recording": True,
#   "data_processing": True,
#   "ai_interaction": False,
#   "marketing": False
# }

# Revoke consent
await consent_manager.revoke_consent(
    tenant_id=uuid_obj,
    caller_phone="+919876543210",
    consent_type="recording"
)
```

### Record Calls

```python
# Start
recording_id = await recording_manager.start_recording(
    session_id=uuid_obj,
    tenant_id=uuid_obj
)

# Add audio
for chunk in audio_stream:
    await recording_manager.add_audio_frame(
        recording_id, "caller", chunk
    )

# Stop and upload
metadata = await recording_manager.stop_recording(
    recording_id,
    retention_days=2190  # 6 years
)
print(f"Stored at: {metadata.storage_path}")

# Verify integrity
is_valid = await recording_manager.verify_integrity(
    metadata.recording_id
)

# Delete
await recording_manager.delete_recording(
    metadata.recording_id,
    reason="user_requested"
)
```

### Analyze Sentiment

```python
# Text only
result = await sentiment_analyzer.analyze_text(
    "Thank you so much! This is great!"
)
print(f"{result.label}: {result.score} (confidence: {result.confidence})")

# With acoustic features
result = await sentiment_analyzer.analyze_turn(
    "That's okay I guess",
    audio_features={
        "pitch_std": 80,
        "volume_db": 72,
        "speech_rate_wps": 4.5
    }
)
print(f"Label: {result.label}")

# Detect trend
sentiments = [...]  # from recent turns
trend = sentiment_analyzer.detect_trend(sentiments)
# Output: "increasing" or "decreasing" or "stable"
```

### Generate Alerts

```python
alerts = await alert_manager.check_and_alert(
    session_id=uuid_obj,
    sentiment=sentiment_result,
    turn_history=recent_turns,
    audio_metrics={
        "volume_db": 75,
        "baseline_volume_db": 60
    }
)

for alert in alerts:
    print(f"[{alert.level}] {alert.title}")
    print(f"  {alert.description}")
    if alert.action_suggested:
        print(f"  → {alert.action_suggested}")

# Cleanup
alert_manager.cleanup_session(session_id)
```

### Route Calls

```python
# Route to provider
provider = await sip_manager.route_call(
    tenant_id=uuid_obj,
    direction="outbound",
    caller_phone="+919876543210",
    called_number="+911234567890",
    compliance_mode="india"
)
# Output: "exotel"

# Initiate call with failover
provider, call_sid = await sip_manager.initiate_outbound_call(
    tenant_id=uuid_obj,
    to_number="+911234567890",
    from_number="+919876543210",
    callback_url="https://api.vaya.local/callback",
    compliance_mode="india"
)
print(f"Call {call_sid} via {provider}")

# Track lines
active = sip_manager.get_concurrent_lines(uuid_obj)
print(f"Active calls: {active}")

# End call
await sip_manager.end_call(uuid_obj, provider)
```

---

## Run Tests

```bash
# All
pytest services/voice-pipeline/tests/ -v

# Specific
pytest services/voice-pipeline/tests/test_sentiment.py::test_positive_sentiment -v

# With coverage
pytest services/voice-pipeline/tests/ --cov=app --cov-report=html
```

---

## Check Metrics

Prometheus endpoints (when running):
- `http://localhost:8100/metrics`

Key metrics:
```
phi_detected_total{entity_type="SSN"}
sentiment_analysis_latency_ms
sentiment_alerts_triggered_total{trigger_type="sentiment_drop",level="yellow"}
calls_routed_total{provider="exotel",direction="outbound"}
```

---

## Error Handling

All async functions fail gracefully:

```python
try:
    redacted = await redactor.redact_transcript(text)
except Exception as e:
    logger.error("redaction_failed", error=str(e))
    return text  # Return original if redaction fails
```

---

## Integration in Orchestrator

```python
async def handle_call_turn(session_id, tenant_id, transcript, audio_chunk):
    # 1. Redact
    redacted = await phi_redactor.redact_transcript(transcript)

    # 2. Log audit
    await audit_logger.log_event(
        tenant_id=tenant_id,
        actor_type="ai",
        action="call_started",
        resource_type="call",
        resource_id=str(session_id)
    )

    # 3. Analyze sentiment
    sentiment = await sentiment_analyzer.analyze_turn(
        transcript,
        audio_features=extract_audio_features(audio_chunk)
    )

    # 4. Generate alerts
    alerts = await alert_manager.check_and_alert(
        session_id, sentiment, turn_history
    )

    # 5. Process (return to LLM, etc)
    return {
        "redacted_transcript": redacted,
        "sentiment": sentiment,
        "alerts": alerts
    }
```

---

## Environment Variables

```bash
# Twilio
TWILIO_ACCOUNT_SID=ACxxxx
TWILIO_AUTH_TOKEN=token

# Exotel
EXOTEL_API_KEY=key
EXOTEL_API_TOKEN=token
EXOTEL_SID=sid

# MinIO
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=vaya_minio
MINIO_SECRET_KEY=vaya_minio_2026
MINIO_BUCKET_RECORDINGS=vaya-recordings

# Database
DATABASE_URL=postgres://user:pass@localhost/vaya
```

---

## Support

- **Docs**: See `COMPLIANCE_SENTIMENT_TELEPHONY.md` for full details
- **Tests**: Check test files for usage examples
- **Issues**: All errors logged to structlog and Prometheus

**Happy compliance! 🔒**
