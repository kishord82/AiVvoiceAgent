# Vaya — Getting Started Guide

## Prerequisites

- Docker & Docker Compose (v2.0+)
- Go 1.23+
- Python 3.12+
- Node.js 20+ (for Next.js)
- PostgreSQL client (psql)

## 1. Clone & Setup

```bash
cd /path/to/AiVvoiceAgent

# Copy env template
cp .env.example .env

# Review and edit .env if needed
# (defaults work for local dev)
```

## 2. Start Infrastructure

```bash
# Start all Docker services
make docker-up

# Wait for healthchecks (~30 seconds)
# Verify services are running
docker compose -f docker/docker-compose.yml ps
```

Expected services:
- postgres (healthy)
- redis (healthy)
- minio (healthy)
- nats, temporal, vault, keycloak, prometheus, grafana, loki, jaeger

## 3. Setup Database

```bash
# Run migrations (all 5 sets)
make migrate

# Seed test data (tenants, KB, providers, etc)
make seed

# Verify with psql
make psql

# Query example:
# SELECT id, name, slug FROM vaya.tenants;
# SELECT COUNT(*) FROM vaya.knowledge_entries;
# \q  (to exit)
```

## 4. Install Service Dependencies

### Control Plane (Go)
```bash
cd services/control-plane
go mod download
cd ../..
```

### Voice Pipeline (Python)
```bash
cd services/voice-pipeline
python3 -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -e ".[dev]"
cd ../..
```

### Dashboard (React)
```bash
cd services/dashboard
npm install
cd ../..
```

## 5. Run Services

### Option A: All services at once
```bash
make dev
# This runs voice pipeline, control plane, and dashboard in parallel
# Press Ctrl+C to stop all
```

### Option B: Individual services
```bash
# Terminal 1: Voice Pipeline
make dev-voice
# Listens on http://localhost:8100
# Healthcheck: curl http://localhost:8100/health
```

```bash
# Terminal 2: Control Plane
make dev-control
# Listens on http://localhost:8200
# Healthcheck: curl http://localhost:8200/health
```

```bash
# Terminal 3: Dashboard
make dev-dashboard
# Listens on http://localhost:3000
# Opens in browser automatically
```

## 6. Verify Everything Works

```bash
# Health checks
curl http://localhost:8100/health  # Voice Pipeline
curl http://localhost:8200/health  # Control Plane
curl http://localhost:3000         # Dashboard

# Check databases
make psql
  SELECT COUNT(*) FROM vaya.tenants;
  \q

# Check Redis
make redis-cli
  PING
  exit
```

## 7. Access Services

| Service | URL | Purpose |
|---------|-----|---------|
| Dashboard | http://localhost:3000 | UI home page |
| Control Plane | http://localhost:8200 | API Gateway |
| Voice Pipeline | http://localhost:8100 | Voice processing |
| PostgreSQL | localhost:5432 | Database |
| Redis | localhost:6379 | Cache |
| MinIO Console | http://localhost:9001 | S3 storage |
| Keycloak | http://localhost:8080 | Identity |
| Vault | http://localhost:8201 | Secrets |
| Prometheus | http://localhost:9090 | Metrics |
| Grafana | http://localhost:3001 | Dashboards |
| Loki | http://localhost:3100 | Logs |
| Jaeger | http://localhost:16686 | Traces |
| Temporal UI | http://localhost:8233 | Workflows |

## 8. Run Tests

```bash
# All tests
make test

# Individual services
make test-voice       # Python pytest
make test-control     # Go tests
make test-dashboard   # React tests

# With coverage
make test-coverage    # Generates coverage.html
```

## 9. Lint & Format

```bash
# Check code quality
make lint

# Auto-format all code
make fmt
```

## 10. Build for Production

```bash
# Build all binaries
make build

# Outputs: bin/control-plane (binary)
#          services/dashboard/.next/ (Next.js build)
```

## 11. Development Tips

### Hot Reload
- **Go** (Air): Changes to `.go` files auto-restart server (see `.air.toml`)
- **Python** (uvicorn): Changes to `.py` files auto-reload (uvicorn --reload)
- **React** (Next.js): Changes to `.tsx` files auto-refresh in browser

### Database Migrations
```bash
# Create a new migration
# (you'll need to add migration script to Makefile)
cd migrations && sqlc generate

# Rollback last migration
make migrate-down

# Reset DB (danger!)
# make db-reset  # drops + migrates up + seeds
```

### API Testing
```bash
# Test a control plane endpoint
curl -X GET http://localhost:8200/api/v1/tenants \
  -H "Authorization: Bearer $(your-jwt-token)"

# List voice sessions
curl -X GET http://localhost:8100/api/v1/sessions/active

# Test webhook
curl -X POST http://localhost:8100/api/v1/calls/inbound \
  -H "Content-Type: application/json" \
  -d '{"call_sid": "test-123"}'
```

### PostgreSQL Queries
```bash
# Open psql
make psql

# Useful queries:
SELECT * FROM vaya.tenants;
SELECT COUNT(*) FROM vaya.call_sessions WHERE DATE(created_at) = TODAY;
SELECT * FROM audit.audit_log ORDER BY id DESC LIMIT 10;
SELECT * FROM vaya.consent_records WHERE is_granted = true;

# Check RLS
SET app.current_tenant = 'wrong-tenant-uuid';
SELECT * FROM vaya.call_sessions;  -- Should return 0 rows (RLS working)
```

### Redis Cache
```bash
# Open redis-cli
make redis-cli

# Useful commands:
KEYS *                    # See all keys
GET session:123           # Get specific key
TTL session:123          # Check expiry
FLUSHDB                  # Clear cache (dev only)
exit
```

## 12. Common Issues & Solutions

### "Connection refused" on port 8200
- Check if Go server is running: `ps aux | grep control-plane`
- Check port: `lsof -i :8200`
- Try: `make dev-control` again

### "UNIQUE constraint violated" on migrations
- Migrations may have already run
- Check: `SELECT * FROM schema_migrations;` in psql
- Fix: Ensure migrations are idempotent or rollback + re-run

### Python venv issues
```bash
cd services/voice-pipeline
deactivate  # Exit current venv
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

### Node modules out of sync
```bash
cd services/dashboard
rm -rf node_modules package-lock.json
npm install
```

### Docker services won't start
```bash
# Check logs
make docker-logs

# Restart specific service
docker compose -f docker/docker-compose.yml restart postgres

# Full reset (removes volumes!)
make docker-down
docker volume rm vaya_postgres_data vaya_redis_data
make docker-up
```

## 13. Next Development Tasks

1. **Control Plane Handlers**
   - Implement database access layer
   - Add JWT middleware
   - Implement RLS context setting
   - Test tenant isolation

2. **Voice Pipeline**
   - Pipecat orchestrator integration
   - LLM decision engine (4-tier routing)
   - Presidio PII redaction
   - Telephony adapters (Twilio, Exotel)

3. **Dashboard Pages**
   - /supervisor — realtime calls, sentiment, latency
   - /admin/tenants — CRUD
   - /admin/knowledge — KB editor
   - /admin/providers — directory
   - /admin/personas — voice config
   - /admin/analytics — usage, costs

4. **Integrations**
   - Sarvam AI (STT/TTS)
   - Azure OpenAI (LLM)
   - Twilio/Exotel (SIP)
   - Keycloak (auth)
   - Vault (secrets)

## 14. Documentation Files

Read in this order:
1. **README.md** — Project overview
2. **ARCHITECTURE.md** — System design, data flows
3. **SCAFFOLD_SUMMARY.md** — Complete scaffold inventory
4. **GETTING_STARTED.md** — This file

## 15. Git Workflow

```bash
# Before committing
make fmt      # Format code
make lint     # Check quality
make test     # Run tests

# Commit changes
git add .
git commit -m "track-X: description of change"

# Push (if authorized)
git push origin branch-name
```

## Support

- Check logs: `make docker-logs`
- Database: `make psql`
- Cache: `make redis-cli`
- Service logs: Look in each service's output terminal

Good luck building Vaya!
