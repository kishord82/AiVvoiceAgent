# Vaya — AI Voice Operations Platform

Enterprise-grade AI voice assistant for hospitals, hotels, restaurants, and high-call-volume businesses.

## Architecture
- **Voice Pipeline**: Python 3.12 + Pipecat + FastAPI (streaming voice processing)
- **Control Plane**: Go 1.23 + Gin (API gateway, tenant management, fleet ops)
- **Dashboard**: React 19 + Next.js 15 + TypeScript 5 (supervisor + admin portal)
- **Infrastructure**: PostgreSQL 16, Redis 7, MinIO, NATS, Temporal, Keycloak, Vault

## Quick Start
```bash
make docker-up    # Start infrastructure
make migrate      # Run database migrations
make seed         # Seed test data
make dev          # Start all services
```

## Services
| Service | Port | Language |
|---------|------|----------|
| Voice Pipeline | 8100 | Python |
| Control Plane API | 8200 | Go |
| Dashboard | 3000 | React/Next.js |
| PostgreSQL | 5432 | - |
| Redis | 6379 | - |
| MinIO | 9000/9001 | - |
| NATS | 4222/8222 | - |
| Temporal | 7233/8233 | - |
| Keycloak | 8080 | - |
| Vault | 8201 | - |
| Prometheus | 9090 | - |
| Grafana | 3001 | - |
| Jaeger | 16686 | - |
| Loki | 3100 | - |
