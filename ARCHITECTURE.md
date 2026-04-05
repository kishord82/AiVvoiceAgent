# Vaya Architecture Overview

## System Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Frontend (React 19 + Next.js 15)                │
│  ┌──────────────────────────┐    ┌──────────────────────────────────┐  │
│  │  Supervisor Dashboard    │    │  Admin Portal                    │  │
│  │  - Live calls            │    │  - Tenant management             │  │
│  │  - Sentiment/latency     │    │  - Knowledge base editor         │  │
│  │  - Supervisor controls   │    │  - Provider directory            │  │
│  │  - Escalation queue      │    │  - Voice personas                │  │
│  └──────────────────────────┘    └──────────────────────────────────┘  │
│  Port: 3000 (TanStack Query, Zustand, Tailwind, Recharts)              │
└────────────────┬─────────────────────────────────────────────────────────┘
                 │ HTTP + WebSocket (Supervisor realtime)
┌────────────────v─────────────────────────────────────────────────────────┐
│                      Control Plane (Go 1.23 + Gin)                       │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │  REST API Gateway                                                   │ │
│  │  ├─ Tenant Management (create, update, list)                       │ │
│  │  ├─ Knowledge Base CRUD                                            │ │
│  │  ├─ Provider Directory (staff, phonetic aliases)                   │ │
│  │  ├─ Voice Personas (language, TTS config, greeting)                │ │
│  │  ├─ Call Sessions & Transcripts (query by tenant)                  │ │
│  │  ├─ Usage Metering (hourly, daily summaries)                       │ │
│  │  ├─ Feature Flags (platform + tenant overrides)                    │ │
│  │  ├─ Audit Log (hash-chain immutable)                               │ │
│  │  └─ CSV Onboarding (providers, departments, KB)                    │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│  Port: 8200 (air hot reload, Prometheus /metrics)                        │
└────────────────┬──────────────────────────────────────────────────────────┘
                 │ gRPC or HTTP
┌────────────────v──────────────────────────────────────────────────────────┐
│              Voice Pipeline (Python 3.12 + FastAPI + Pipecat)             │
│  ┌──────────────────────────────────────────────────────────────────────┐ │
│  │  SIP Signaling (Webhooks from Twilio, Exotel)                       │ │
│  │  ├─ Inbound call receipt → call_sessions.id created                │ │
│  │  ├─ Outbound call initiation                                        │ │
│  │  └─ Call state transitions (connected, in_progress, ended)          │ │
│  └──────────────────────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────────────────────┐ │
│  │  Streaming Voice Pipeline (Pipecat)                                 │ │
│  │  ┌─────────┐  ┌────────┐  ┌─────────┐  ┌──────────────┐  ┌────────┐│ │
│  │  │   STT   │→ │ VAD    │→ │  NLU    │→ │ LLM Decision │→ │ TTS    ││ │
│  │  │ Deepgram│  │ Engine │  │ (config)│  │ Tier 0-3     │  │Sarvam/ ││ │
│  │  │ Sarvam  │  │Barge-in│  │         │  │ LLMs         │  │Azure   ││ │
│  │  │ Cartesia│  │        │  │         │  │              │  │        ││ │
│  │  └─────────┘  └────────┘  └─────────┘  └──────────────┘  └────────┘│ │
│  │     in                  Tier0/Tier1              Tier2/Tier3   out   │ │
│  └──────────────────────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────────────────────┐ │
│  │  Decision Engine (4-tier LLM routing)                               │ │
│  │  Tier 0: Config rules (hours, routing)                             │ │
│  │  Tier 1: Cached responses (Redis)                                   │ │
│  │  Tier 2: Fast LLM (gpt-4o-mini, Llama 2)                           │ │
│  │  Tier 3: Advanced LLM (gpt-4, Claude Opus)                         │ │
│  │  Fallback: Supervisor escalation                                    │ │
│  └──────────────────────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────────────────────┐ │
│  │  Compliance & Post-Processing                                       │ │
│  │  ├─ DPDP Consent tracking (recording, AI interaction)              │ │
│  │  ├─ PII Redaction (Presidio: SSN, PAN, Aadhaar, bank accounts)    │ │
│  │  ├─ Real-time Sentiment analysis                                    │ │
│  │  ├─ Acoustic classifier (optional: emotion, speaker ID)            │ │
│  │  ├─ Supervisor whisper / takeover                                   │ │
│  │  └─ Recording upload (MinIO S3)                                    │ │
│  └──────────────────────────────────────────────────────────────────────┘ │
│  Port: 8100 (uvicorn hot reload, Prometheus /metrics, WebSocket for calls)│
└────────────────┬────────────────────────────────────────────────────────────┘
                 │
       ┌─────────┴─────────┬──────────────┬──────────────┐
       │                   │              │              │
┌──────v──────┐  ┌─────────v─────┐  ┌───v────────┐  ┌──v─────────────┐
│ PostgreSQL  │  │  Redis Cache  │  │  MinIO S3  │  │  NATS Queue    │
│ 16          │  │  7            │  │  Recordings│  │  (Temporal     │
│ - Tenants   │  │  - Session    │  │  - Consent │  │  workflows)    │
│ - KB        │  │  - Cache      │  │  - Call    │  │                │
│ - Calls     │  │  - Rate limit │  │  - Audit   │  │  Message Bus   │
│ - Audit     │  │  - Metrics    │  │            │  │  - Events      │
│ - RLS       │  │               │  │            │  │  - Notifications
│ - Hash-chain│  │               │  │            │  │                │
└─────────────┘  └───────────────┘  └────────────┘  └────────────────┘
```

## Data Flow

### Inbound Call Flow

```
Caller (Phone)
     ↓
  Twilio/Exotel SIP
     ↓
Voice Pipeline (/webhooks/twilio/voice)
     ↓
├─ Check consent_records (recording, ai_interaction)
├─ Create call_sessions row
├─ Create conversation_turns with turn 0 (system greeting)
├─ TTS (Sarvam): "Namaste, main Vaya hoon..."
├─ Record greeting, listen for user input (VAD + barge-in)
     ↓
User Speech → STT → NLU → Intent Classification
     ↓
LLM Decision Engine
├─ Tier 0: Check config rules (routing, hours)
├─ Tier 1: Check Redis cache
├─ Tier 2: Call gpt-4o-mini (config-guided)
├─ Tier 3: Escalate to gpt-4 / Claude if Tier 2 unsure
     ↓
Response Generation (TTS)
     ↓
├─ Extract entities (doctor name, department)
├─ PII Redaction (Presidio) before logging
├─ Sentiment analysis
├─ Update conversation_turns
├─ Record tokens, latency, LLM tier used
     ↓
User hears response
     ↓
Loop: Expect input → STT → Decision → TTS...
     ↓
(Call ends or supervisor transfers)
     ↓
├─ Finalize call_sessions (status=completed)
├─ Upload recording to MinIO
├─ Insert audit.audit_log (hash-chain)
├─ Insert usage_records (call minutes, tokens, cost)
├─ Update usage_daily_summary
└─ Update feature_flags if applicable
```

### Supervisor Interaction

```
Supervisor Dashboard (WebSocket to /ws/supervisor/:tenant_id)
     ↓
Listen (read-only monitoring)
├─ Realtime: active sessions, sentiment, latency p95, barge-in counts
├─ Transcript displayed in real-time
├─ Can see caller phone, intent, escalation reason
     ↓
Whisper (send message to AI agent only, not caller)
├─ POST /api/v1/sessions/{id}/supervisor/whisper
├─ Message sent via NATS to voice pipeline
├─ AI agent reads and acknowledges (no interruption)
     ↓
Takeover (supervisor becomes call handler)
├─ POST /api/v1/sessions/{id}/supervisor/takeover
├─ Status changed to 'supervised'
├─ Supervisor voice replaces AI
├─ conversation_turns speaker='supervisor'
     ↓
Release (AI agent resumes)
├─ Status back to 'in_progress'
├─ Supervisor releases call
```

## Database Schema Highlights

### Multi-Tenancy (RLS)

Every table with `tenant_id`:
```sql
CREATE POLICY tenant_isolation ON tenants
    USING (id = current_setting('app.current_tenant', true)::uuid);
```

Every request must call:
```sql
SET LOCAL app.current_tenant = $1;  -- tenant_id from JWT
```

### Immutable Audit Log (Hash-Chain)

```sql
-- Tamper detection: verify chain integrity
SELECT
  id, event_id, prev_hash, current_hash,
  encode(digest(prev_hash || event_id || tenant_id || action || created_at, 'sha256'), 'hex') as expected_hash,
  (encode(digest(prev_hash || event_id || tenant_id || action || created_at, 'sha256'), 'hex') = current_hash) as is_valid
FROM audit.audit_log
ORDER BY id DESC
LIMIT 10;
```

### Recording Retention + Encryption

```
recordings.retention_until   -- DPDP: auto-delete after N days
recordings.encryption_key_id -- Vault reference
recordings.checksum_sha256   -- Data integrity
recordings.storage_path      -- MinIO S3 path
```

### Feature Flags (Rollout Control)

```json
{
  "name": "SENTIMENT_ENABLED",
  "is_enabled": true,  -- platform default
  "tenant_overrides": {
    "tenant-uuid-123": false,  -- this tenant opts out
    "tenant-uuid-456": true
  }
}
```

## Observability Stack

| Layer | Tool | Purpose |
|-------|------|---------|
| Metrics | Prometheus | Latency (p50, p95), tokens, calls, costs, errors |
| Logs | Loki + Structlog | Structured logs with PII redaction |
| Traces | Jaeger | Request tracing across voice pipeline stages |
| Dashboards | Grafana | Real-time supervisor view, analytics |

## Compliance & Security

1. **DPDP (India)**: Consent tracking, PII redaction, data residency
2. **HIPAA (US)**: PHI audit trail, encryption at rest/transit, access controls
3. **JWT Auth**: Keycloak + TOTP MFA
4. **Secrets**: HashiCorp Vault (Transit engine for FLE)
5. **RLS**: PostgreSQL row-level security per tenant
6. **PII Redaction**: Presidio on all logs (SSN, PAN, Aadhaar, bank account)

## Development Workflow

### Track 1: Database (Migrations)
- 5 migrations, all reversible
- Ready for dependent tracks

### Track 2: Control Plane API
- Implement handlers (DB queries)
- Add middleware (auth, RLS)
- CSV upload → bulk inserts

### Track 3: Voice Pipeline
- Implement Pipecat orchestrator
- LLM decision engine (4-tier routing)
- Compliance (PII redaction, consent)
- Telephony adapters (Twilio, Exotel)

### Track 4: Dashboard
- Supervisor realtime page (WebSocket)
- Admin CRUD pages
- Analytics dashboards
- CSV export

All tracks can develop in parallel using mocks for dependencies.

## Testing Strategy

| Type | Tool | Coverage |
|------|------|----------|
| Unit | Vitest (React), pytest (Python), go test (Go) | Service functions, handlers |
| Integration | Supertest (Go), httpx (Python) | API → DB with test database |
| RLS | pytest | Verify cross-tenant access denied |
| E2E | Cypress/Playwright | Full call flow simulation |
| Load | k6 | Concurrent calls, metering accuracy |

## Deployment Target

- **Dev**: Docker Compose (local)
- **Staging**: Kubernetes (ARM64 Ampere A1, India region)
- **Prod**: Multi-region (India primary, USA failover)

All infrastructure configs in `docker/` subdirectory.
