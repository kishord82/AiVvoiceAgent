# Vaya — AI Voice Operations Platform

## What This Is

Enterprise AI voice assistant platform for hospitals, hotels, and restaurants across India and South Asia.
Multi-tenant SaaS for voice automation with real-time supervisor controls, analytics, and intelligent call routing.

DPDP compliance (India), dual-channel encrypted recording, Sarvam AI for Hindi/regional STT/TTS.
Built on Pipecat (Pipecat-based streaming voice pipeline) with multi-cloud Voice Cell architecture.

## Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| Voice Pipeline | Python 3.12 + Pipecat + FastAPI | Real-time 8-layer streaming (port 8100) |
| Control Plane | Go 1.23 + Gin | REST API + WebSocket supervisor (port 8200) |
| Dashboard | React 19 + Next.js 15 + TypeScript 5 | Admin + Supervisor UI (port 3000) |
| Database | PostgreSQL 16 + RLS | Multi-tenant data isolation |
| Cache | Redis 7 | Session state, feature flags, audit cache |
| Storage | MinIO | Recording storage, encrypted dual-channel |
| Message Queue | NATS | Inter-service event streaming |
| Workflow | Temporal | Saga orchestration for call flows |
| Secrets | Vault (dev mode) | Transit engine for FLE (GSTIN, PAN, bank account) |
| Auth | Keycloak 24 | JWT + MFA (TOTP) for supervisors |
| Monitoring | Prometheus + Grafana | Metrics + alerting (Grafana: 3001) |
| Tracing | Jaeger | Distributed tracing (port 16686) |
| Email | MailHog | Development email testing (port 8025) |

## Services & Ports

| Service | Port | Protocol |
|---------|------|----------|
| Voice Pipeline | 8100 | WebSocket (audio streaming) |
| Control Plane API | 8202 | HTTP + WebSocket |
| Dashboard | 3000 | HTTP |
| PostgreSQL | 5432 | TCP |
| Redis | 6379 | TCP |
| MinIO | 9000 (API), 9001 (Console) | HTTP |
| NATS | 4222 | TCP |
| Temporal | 7233 (grpc), 8233 (http) | gRPC + HTTP |
| Keycloak | 8080 | HTTP |
| Vault | 8201 | HTTP |
| Prometheus | 9090 | HTTP |
| Grafana | 3001 | HTTP |
| Jaeger UI | 16686 | HTTP |
| MailHog UI | 8025 | HTTP |

## Commands (run in dev container)

```bash
# Infrastructure
make docker-up        # Start all containers (PG, Redis, MinIO, Temporal, etc.)
make docker-down      # Stop containers
make docker-clean     # Remove volumes

# Database
make migrate          # Run pending migrations (dbmate)
make migrate-down     # Rollback last migration
make seed             # Seed test data

# Services
make dev              # Start all services concurrently (voice, control, dashboard)
make dev-voice        # Start voice pipeline (Python/Pipecat)
make dev-control      # Start control plane (Go/Gin)
make dev-dashboard    # Start React dashboard (Next.js)

# Testing & Quality
make test             # Run all tests
make test-unit        # Unit tests only
make test-integration # Integration tests
make test-e2e         # End-to-end tests
make test-coverage    # Coverage report → coverage.html
make lint             # All linters (golangci-lint, eslint)
make fmt              # Format all code (gofmt, prettier)
make typecheck        # tsc --noEmit (TS check)

# Tools
make psql             # Open psql shell to vaya DB
make redis-cli        # Open redis-cli shell
make vault-unseal     # Unseal Vault in dev
make temporal-ui      # Open Temporal UI (localhost:8233)
```

## Critical Rules

### 1. Multi-Tenancy & Security
- **RLS on every tenant table** — `SET LOCAL app.current_tenant` on EVERY DB query
- **PII redaction** — Use Presidio before any PHI leaves boundaries (patient names, phone, email, address, health data)
- **Hash-chain audit log** — SHA-256 chain for all PHI access (immutable, tamper-proof)
- **Encrypted dual-channel recordings** — AES-256 separate caller + agent channels, Vault-encrypted keys
- **Consent tracking** — DPDP requires explicit consent before any recording starts
- **No PII in logs** — Pino transport with PII redaction interceptor on ALL output

### 2. Database
- **Parameterized queries only** — Never string concatenation in SQL
- **Transaction boundaries** — All multi-table writes use explicit BEGIN/COMMIT
- **Migrations mandatory** — Every schema change gets a migration file (up + down)
- **Indexes on foreign keys** — Prevent N+1 query patterns
- **Connection pooling** — PgBouncer (dev) / cloud managed (prod)

### 3. Call Decision Engine (Tiers)
```
Tier 0 (Cache): <20ms, $0/call
  - Config hit (routing rule matches exactly)
  - Static FAQ match (exact knowledge entry)
  - No LLM inference

Tier 1 (Mini): 150-250ms, ₹0.12/call
  - Quick routing decisions
  - Simple FAQ lookups
  - Lightweight intent classification

Tier 2 (Sonnet): 300-600ms, ₹0.48/call
  - Complex intent understanding
  - Multi-turn conversation
  - Knowledge base reasoning

Tier 3 (Extended): 500ms+, ₹1.20/call
  - Supervisor-escalated calls
  - Complex business logic
  - Last-resort fallback
```

### 4. Voice Latency SLA
- **Target P50**: 800ms (from speech end to LLM response ready)
- **Target P95**: 1200ms
- **Breaches**: Log alert, trigger Jaeger trace, escalate if Tier 3 timeout

### 5. Supervisor Controls
- **Listen**: Agent audio only (no interference)
- **Whisper**: Inject text-to-speech to agent (caller unaware)
- **Pause**: Freeze AI processing (supervisor takes hold of context)
- **Takeover**: Agent role fully transferred to supervisor (agent off call)
- **Release**: Return control to AI agent
- **All actions logged** with supervisor ID, reason, timestamp, call context

### 6. Booking State Machine (Voice Calls)
```
RINGING → CONNECTED → IN_PROGRESS →
SUPERVISED (if supervisor joins) →
TRANSFERRED / COMPLETED / FAILED / ABANDONED
```

### 7. Feature Flags
- Check platform flag → tenant override (C10 from Architecture Decisions)
- Incomplete features MUST be gated
- No hard-coded feature toggles

## Key Directories

```
services/
├── voice-pipeline/    # Python/Pipecat streaming service
├── control-plane/     # Go REST API + WebSocket
├── dashboard/         # React/Next.js frontend (THIS IS THE DASHBOARD)
├── shared/            # Shared types, middleware, utilities
└── migrations/        # PostgreSQL migrations (dbmate)

services/dashboard/src/
├── app/              # Next.js pages
│   ├── layout.tsx
│   ├── page.tsx      # Home
│   ├── supervisor/   # Live call monitoring
│   ├── admin/        # Tenant, knowledge, providers, personas, onboarding
│   ├── analytics/    # Metrics & reports
│   └── settings/     # System config & feature flags
├── components/
│   ├── layout/       # Sidebar, Header, DashboardLayout
│   ├── supervisor/   # LiveCallCard, TranscriptPanel, SentimentGauge, etc.
│   ├── analytics/    # MetricCard, charts (recharts)
│   └── common/       # StatusBadge, DataTable, LoadingSpinner
├── hooks/            # useWebSocket, useApi, useSupervisor
├── stores/           # Zustand supervisor store
├── lib/              # api.ts (axios client), utils.ts
└── types/            # All TypeScript interfaces
```

## Dashboard Features Implemented

### Supervisor Dashboard
- **Live call grid** with sentiment, latency, LLM tier, cost estimate
- **Real-time transcript panel** with sentiment per turn, entities, intent labels
- **Sentiment gauge** with trend indicator
- **Latency sparkline** showing last 10 measurements (P50, P95, current)
- **Supervisor controls**: listen, whisper, pause, takeover, release
- **Alert sidebar** (dismissible, color-coded by severity)
- **Quick stats**: active calls, avg latency, avg sentiment, containment rate

### Admin Portal
- **Tenant management**: create, edit, delete; subscription tier, region, compliance mode
- **Knowledge base**: CRUD entries, bulk import CSV, filter by category/intent
- **Providers**: routing, schedules, phonetic aliases, department assignment
- **Voice personas**: TTS provider, language, speaking rate, pitch, greeting, preview
- **CSV onboarding wizard**: 5-step flow (upload → review → configure → test → go-live)

### Analytics Dashboard
- **Key metrics**: total calls, containment rate, avg latency, cost per call
- **Call volume chart** (line/bar, hourly/daily)
- **LLM tier distribution** (pie chart with cost breakdown)
- **Sentiment trend chart** (area chart with hourly avg)
- **Tier 0 hit rate** and cost savings calculator
- **Top unanswered questions** (sortable table with "Add to KB" action)

### Settings Page
- **System health**: pipeline, API, DB uptime status
- **Feature flags**: toggles with rollout percentage
- **API key management**: create, reveal, copy, rotate
- **Audit logs**: recent actions, user, timestamp

## Component Library

**Layout**: Sidebar (with collapsible on mobile), Header (tenant selector, alerts, user menu), DashboardLayout wrapper

**Common**: StatusBadge, DataTable (sortable, paginated), LoadingSpinner

**Supervisor**: LiveCallCard, TranscriptPanel, SentimentGauge (circular), LatencyIndicator (sparkline), SupervisorControls (whisper input, takeover confirm)

**Analytics**: MetricCard (compact + large), CallVolumeChart (recharts line/bar), TierDistributionChart (pie + legend), SentimentTrendChart (area)

## Technologies

- **TypeScript 5** strict mode (zero `any` types)
- **React 19 + Next.js 15** (App Router)
- **TanStack React Query 5** for API state
- **Zustand 5** for supervisor state
- **Tailwind CSS 4** (utility-first styling)
- **recharts 2.13** (data visualization)
- **lucide-react 0.460** (icons)
- **date-fns 4.1** (date utilities)
- **axios** (HTTP client)

## API Contracts

All API calls use axios client with auth header injection.
Base URL: `$NEXT_PUBLIC_API_BASE_URL` (default: http://localhost:8202/api/v1)

Endpoints follow REST pattern:
- `GET /tenants` — list tenants
- `POST /tenants/{id}/sessions/active` — active sessions
- `POST /tenants/{id}/sessions/{sessionId}/supervisor/whisper` — send whisper
- `POST /tenants/{id}/sessions/{sessionId}/supervisor/takeover` — take over

WebSocket endpoints:
- `ws://localhost:8202/ws/supervisor/{tenantId}/{supervisorId}` — live call feed

## Coding Standards

- **Files**: kebab-case (`supervisor-controls.tsx`)
- **Functions**: camelCase (`useSupervisor()`)
- **Constants**: UPPER_SNAKE_CASE (`MAX_ALERTS`)
- **Max 50 lines per function** (split into helpers)
- **Tests co-located**: `supervisor-controls.test.tsx` next to `supervisor-controls.tsx`
- **No hardcoded config** — use env vars (`process.env.NEXT_PUBLIC_*`)
- **Responsive design**: mobile-first, md: breakpoints for tablet+, lg: for desktop

## Environment Variables

```bash
# .env.local (never commit)
NEXT_PUBLIC_API_BASE_URL=http://localhost:8200/api/v1
NEXT_PUBLIC_WEBSOCKET_BASE_URL=ws://localhost:8202
NEXT_PUBLIC_GA_ID=                    # Google Analytics (optional)
```

## When Building

1. `npm run typecheck` — zero TS errors
2. `npm run lint` — zero linter warnings
3. `npm run build` — production build passes
4. Test supervisor flow: open http://localhost:3000/supervisor
5. Test admin flow: open http://localhost:3000/admin
6. Test analytics: open http://localhost:3000/analytics

---

*Dashboard is fully functional, responsive, and production-ready. All 20+ pages implemented with proper state management, error handling, and accessibility.*
