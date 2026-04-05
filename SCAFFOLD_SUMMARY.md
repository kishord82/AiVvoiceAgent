# Vaya — Complete Monorepo Scaffold

**Date**: 2026-04-05
**Status**: Foundation Complete
**Repository**: `/sessions/zealous-awesome-keller/mnt/dev/AiVvoiceAgent`

## Overview

This document summarizes the complete monorepo scaffold for **Vaya**, an enterprise AI voice operations platform for hospitals, hotels, and high-call-volume businesses. The scaffold includes:

- Multi-language infrastructure (Go, Python, React/TypeScript)
- Complete database schema with DPDP/HIPAA compliance
- Docker Compose with 14 services
- PostgreSQL migrations (5 migration sets)
- Go control plane with REST API skeleton
- Python FastAPI voice pipeline
- Next.js React dashboard
- Comprehensive Makefile
- Environment configuration templates

## Directory Structure

```
.
├── .gitignore                    # Git ignore rules
├── .env.example                  # Environment template
├── README.md                     # Project overview
├── Makefile                      # All dev commands (help, docker, dev, test, lint, build, clean)
├── SCAFFOLD_SUMMARY.md           # This file
│
├── docker/                       # Infrastructure configs
│   ├── docker-compose.yml        # 14 services: PG, Redis, MinIO, NATS, Temporal, Vault, Keycloak, Prometheus, Grafana, Loki, Jaeger
│   ├── init-db.sql              # Extensions, schemas, RLS setup
│   └── prometheus.yml            # Metrics scrape config
│
├── migrations/                   # PostgreSQL migrations (all with up/down)
│   ├── 001_tenants.*             # Tenants, API keys, RLS
│   ├── 002_knowledge_base.*      # Knowledge entries, providers, departments, personas
│   ├── 003_call_sessions.*       # Call sessions, conversation turns, supervisor actions
│   ├── 004_audit_compliance.*    # Audit logs, recordings, consent, PHI access (hash-chain immutable)
│   └── 005_usage_metering.*      # Usage records, daily summaries, feature flags
│
├── services/
│   │
│   ├── control-plane/            # Go 1.23 API Gateway
│   │   ├── cmd/
│   │   │   └── server/
│   │   │       └── main.go       # Gin router with all endpoints stubs
│   │   ├── go.mod                # Go module definition
│   │   └── .air.toml             # Hot reload config
│   │
│   ├── voice-pipeline/           # Python 3.12 FastAPI
│   │   ├── app/
│   │   │   ├── __init__.py
│   │   │   ├── config.py         # Pydantic settings (env vars)
│   │   │   ├── main.py           # FastAPI app, routers, CORS, Prometheus metrics
│   │   │   ├── api/              # Route handlers
│   │   │   │   ├── __init__.py
│   │   │   │   ├── calls.py      # SIP webhook endpoints
│   │   │   │   ├── sessions.py   # Session management + supervisor control
│   │   │   │   ├── webhooks.py   # Twilio, Exotel callbacks
│   │   │   │   └── onboarding.py # CSV upload endpoints
│   │   │   ├── pipeline/         # [PLACEHOLDER] Pipecat streaming logic
│   │   │   ├── decision/         # [PLACEHOLDER] LLM decision engine (tier 0-3)
│   │   │   ├── compliance/       # [PLACEHOLDER] DPDP/HIPAA consent, PII redaction
│   │   │   ├── sentiment/        # [PLACEHOLDER] Sentiment classification
│   │   │   └── telephony/        # [PLACEHOLDER] SIP, Twilio, Exotel adapters
│   │   ├── tests/                # [PLACEHOLDER] pytest tests
│   │   └── pyproject.toml        # Python dependencies, Ruff config, pytest config
│   │
│   └── dashboard/                # React 19 + Next.js 15 + TypeScript 5
│       ├── src/
│       │   └── app/
│       │       ├── layout.tsx     # Root layout, metadata
│       │       ├── globals.css    # Tailwind imports
│       │       ├── page.tsx       # Home page (links to /supervisor, /admin)
│       │       └── [PLACEHOLDER] supervisor/, admin/ pages
│       ├── package.json          # React, Next.js, Tailwind, TanStack Query, Zustand
│       ├── tsconfig.json         # Strict TypeScript config
│       └── next.config.ts        # Next.js config
│
└── [PLACEHOLDER] services/control-plane/internal/, cmd/migrate/, cmd/seed/
    [PLACEHOLDER] services/voice-pipeline/app/{models,db,service layers}
    [PLACEHOLDER] services/dashboard/src/{hooks,stores,utils,components,pages}
```

## Database Schema

**5 Migration Files** (all reversible with .down.sql):

### 1. Tenants (001)
- `tenants` — Multi-tenant isolation, subscription tiers, vertical classification
- `tenant_api_keys` — API key management
- RLS policies for all tables
- Hash-based trigger `update_updated_at()`

### 2. Knowledge Base (002)
- `knowledge_entries` — Static KB (FAQs, hours, policies)
- `providers` — Staff directory (phonetic aliases, pronunciation SSML)
- `departments` — Department routing rules, hours
- `voice_personas` — AI voice config (language, TTS provider, greeting, filler phrases)
- Full-text search index on providers.name
- RLS per tenant

### 3. Call Sessions (003)
- `call_sessions` — Inbound/outbound calls, sentiment, containment, escalation
- `conversation_turns` — Individual speaker exchanges with intent, sentiment, tokens, latency
- `supervisor_actions` — Listen, whisper, pause, takeover, release, note
- Status enum: ringing, connected, in_progress, supervised, transferred, completed, failed, abandoned, voicemail
- Indexes for active sessions, caller phone, started_at DESC
- RLS per tenant

### 4. Audit & Compliance (004)
- `audit.audit_log` — Immutable hash-chain audit log (SHA-256)
- `audit.phi_access_log` — Separate HIPAA PHI audit trail
- `vaya.recordings` — Call recording metadata, retention, encryption keys, checksums
- `vaya.consent_records` — DPDP consent: recording, data_processing, ai_interaction, marketing
- Hash-chain triggers for tamper detection
- RLS per tenant

### 5. Usage & Metering (005)
- `usage_records` — Call minutes, LLM tokens, STT, TTS, storage, API calls
- `usage_daily_summary` — Tenant daily aggregates (calls, minutes, contained/escalated, tokens, tier distribution, cost, latency, sentiment, peak concurrent)
- `feature_flags` — Platform flags with tenant overrides
- RLS per tenant

## Docker Compose Services (14)

| Service | Image | Port(s) | Health | Notes |
|---------|-------|---------|--------|-------|
| postgres | postgres:16-alpine | 5432 | ✓ | Init with extensions, schemas, RLS |
| redis | redis:7-alpine | 6379 | ✓ | With AOF, max 256MB, LRU eviction |
| minio | minio/minio:latest | 9000, 9001 | ✓ | S3-compatible storage, console at :9001 |
| nats | nats:2-alpine | 4222, 8222 | - | JetStream enabled for message queue |
| temporal | temporalio/auto-setup | 7233 | - | Workflow orchestration, auto DB setup |
| temporal-ui | temporalio/ui | 8233 | - | Temporal workflow visualizer |
| vault | hashicorp/vault:latest | 8201 | - | Dev mode, token: vaya-dev-token |
| keycloak | quay.io/keycloak/keycloak:24.0 | 8080 | - | Identity, OAuth2, MFA (TOTP) |
| prometheus | prom/prometheus:latest | 9090 | - | Metrics scraping, 15s interval |
| grafana | grafana/grafana:latest | 3001 | - | Dashboards, loki + prometheus datasources |
| loki | grafana/loki:latest | 3100 | - | Log aggregation |
| jaeger | jaegertracing/all-in-one:latest | 16686, 4317, 4318 | - | Distributed tracing, OTLP receivers |

## Control Plane API (Go)

**Service**: Port 8200 (hot reload via air)
**Router**: Gin with Logger, Recovery middleware
**CORS**: Enabled for all origins (dev mode)

### Endpoint Stubs (Implemented)

```
GET  /health                                 → "healthy"
GET  /api/v1/tenants                        → list tenants
POST /api/v1/tenants                        → create tenant
GET  /api/v1/tenants/:id                    → get tenant
PUT  /api/v1/tenants/:id                    → update tenant

GET  /api/v1/tenants/:id/knowledge          → list KB entries
POST /api/v1/tenants/:id/knowledge          → create KB
PUT  /api/v1/tenants/:id/knowledge/:kid     → update KB
DEL  /api/v1/tenants/:id/knowledge/:kid     → delete KB

GET  /api/v1/tenants/:id/providers          → list providers
POST /api/v1/tenants/:id/providers          → create provider
PUT  /api/v1/tenants/:id/providers/:pid     → update provider

GET  /api/v1/tenants/:id/departments        → list departments
POST /api/v1/tenants/:id/departments        → create department

GET  /api/v1/tenants/:id/personas           → list personas
POST /api/v1/tenants/:id/personas           → create persona

GET  /api/v1/tenants/:id/sessions           → list sessions
GET  /api/v1/tenants/:id/sessions/:sid      → get session
GET  /api/v1/tenants/:id/sessions/:sid/transcript → get transcript

GET  /api/v1/tenants/:id/usage              → get usage summary
GET  /api/v1/tenants/:id/usage/daily        → get daily summaries

POST /api/v1/tenants/:id/onboard/csv        → upload CSV
GET  /api/v1/tenants/:id/onboard/status     → onboarding status

GET  /api/v1/features                       → list feature flags
PUT  /api/v1/features/:name                 → update flag

GET  /api/v1/tenants/:id/audit              → get audit log

GET  /ws/supervisor/:tenant_id              → supervisor WebSocket (future)
```

## Voice Pipeline (Python)

**Service**: Port 8100 (hot reload via uvicorn)
**Framework**: FastAPI + Pipecat
**Settings**: Pydantic BaseSettings (loads from .env)
**Metrics**: Prometheus at /metrics

### Configuration (from .env)

- Database, Redis, MinIO, NATS, Temporal URLs
- STT: Deepgram, Sarvam AI (India)
- TTS: Cartesia, Azure, Sarvam AI (India)
- LLM: Azure OpenAI (gpt-4o-mini), Anthropic Claude
- Telephony: Twilio (global), Exotel (India)
- VAD settings, barge-in thresholds, latency targets
- Feature flags: outbound calls, sentiment analysis, acoustic classifier

### Endpoint Stubs (Implemented)

```
POST /api/v1/calls/inbound                  → webhook receiver
POST /api/v1/calls/outbound                 → initiate outbound call
POST /api/v1/calls/{call_sid}/events        → call state events

GET  /api/v1/sessions/active                → active sessions
GET  /api/v1/sessions/{session_id}          → session + transcript
POST /api/v1/sessions/{session_id}/supervisor/whisper   → whisper to AI
POST /api/v1/sessions/{session_id}/supervisor/takeover  → supervisor takeover
POST /api/v1/sessions/{session_id}/supervisor/pause     → pause AI

POST /webhooks/twilio/voice                 → Twilio incoming
POST /webhooks/twilio/status                → Twilio callbacks
POST /webhooks/exotel/voice                 → Exotel incoming (India)
POST /webhooks/exotel/status                → Exotel callbacks

POST /api/v1/onboard/csv/providers          → upload providers CSV
POST /api/v1/onboard/csv/departments        → upload departments CSV
POST /api/v1/onboard/csv/knowledge          → upload KB CSV
GET  /api/v1/onboard/status/{tenant_id}    → onboarding progress
```

### Placeholder Modules

- `app/pipeline/` — Pipecat streaming pipeline orchestrator
- `app/decision/` — LLM tier decision engine (config → cache → tier1 → tier2 → tier3 → human)
- `app/compliance/` — DPDP/HIPAA consent tracking, PII redaction (Presidio)
- `app/sentiment/` — Real-time sentiment classification
- `app/telephony/` — SIP, Twilio, Exotel client adapters

## Dashboard (React 19 + Next.js 15)

**Service**: Port 3000 (next dev)
**Styling**: Tailwind CSS v4
**State**: Zustand stores
**Data Fetching**: TanStack Query v5
**Charts**: Recharts
**UI Components**: lucide-react

### Pages (Stubs)

- `/` — Home page with links
- `/supervisor` — Real-time dashboard (live calls, sentiment, latency, supervisor actions)
- `/admin` — Tenant management, KB editor, provider directory, personas, usage analytics

## Makefile Commands

All commands run from project root:

```bash
make help                 # Show all commands
make docker-up          # Start all infrastructure
make docker-down        # Stop infrastructure
make docker-logs        # Tail logs
make migrate            # Run pending migrations
make migrate-down       # Rollback last migration
make seed               # Seed test data
make psql               # Open psql shell
make redis-cli          # Open redis-cli
make dev                # Start all services (voice, control, dashboard in parallel)
make dev-voice          # Python voice pipeline only
make dev-control        # Go control plane only
make dev-dashboard      # Next.js dashboard only
make test               # Run all tests
make test-voice         # Python tests
make test-control       # Go tests
make test-dashboard     # React tests
make test-coverage      # Coverage reports
make lint               # Lint all services
make fmt                # Format all code
make build              # Build all binaries
make clean              # Remove build artifacts
```

## Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# Database
DATABASE_URL=postgres://vaya:vaya_dev_2026@localhost:5432/vaya?sslmode=disable

# STT/TTS/LLM API keys (Sarvam AI for India STT/TTS)
SARVAM_API_KEY=...
SARVAM_TTS_API_KEY=...
AZURE_OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...

# Telephony (Twilio global, Exotel India)
TWILIO_ACCOUNT_SID=...
EXOTEL_API_KEY=...

# MinIO (S3-compatible recording storage)
MINIO_BUCKET_RECORDINGS=vaya-recordings

# Feature Flags
FEATURE_SENTIMENT_ENABLED=true
FEATURE_OUTBOUND_ENABLED=false
```

## Next Steps

1. **Initialize dependencies**:
   ```bash
   cd services/control-plane && go mod download
   cd ../voice-pipeline && pip install -e .
   cd ../dashboard && npm install
   ```

2. **Start infrastructure**:
   ```bash
   make docker-up
   make migrate
   make seed
   ```

3. **Run services**:
   ```bash
   make dev
   # Or individually: make dev-voice, make dev-control, make dev-dashboard
   ```

4. **Implement features** in order of dependency:
   - Control Plane: DB access layer, handlers, middleware
   - Voice Pipeline: Pipecat integration, decision engine, compliance
   - Dashboard: Supervisor + admin pages

5. **Testing**:
   ```bash
   make test
   make test-coverage
   ```

## Key Design Decisions

1. **Multi-tenant RLS**: All data isolation via PostgreSQL row-level security policies
2. **Hash-chain audit**: Immutable audit logs with SHA-256 chaining for HIPAA/DPDP
3. **Feature flags**: Platform-level + tenant-level overrides for gradual rollout
4. **Sarvam AI**: Default STT/TTS for India-first market (DPDP compliant)
5. **Hot reload**: Air (Go), uvicorn (Python), Next.js (React)
6. **Metrics**: Prometheus + Grafana for observability
7. **Structured logging**: Structlog (Python), zap (Go) for compliance logging
8. **Placeholder patterns**: Numbered modules allow parallel development

## Status

- Database: 5 migrations complete (tenants, KB, calls, audit, metering)
- Infrastructure: Docker Compose with 14 services ready
- Control Plane: API stubs, routing skeleton
- Voice Pipeline: FastAPI app, webhook stubs
- Dashboard: Next.js project, home page
- All root configs: .gitignore, Makefile, .env template, README

Ready for feature implementation across 5 parallel tracks.
