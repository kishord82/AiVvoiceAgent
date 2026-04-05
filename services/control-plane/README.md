# Vaya Control Plane

Production-ready Go backend for the Vaya AI Voice Operations Platform.

## Architecture

- **Language**: Go 1.22
- **Framework**: Gin (HTTP), pgx (Database), go-redis (Cache)
- **Database**: PostgreSQL 16 with Row-Level Security (RLS)
- **Cache**: Redis 7
- **Logging**: zap (structured logging)
- **Authentication**: JWT with Keycloak integration
- **WebSocket**: Gorilla WebSocket for real-time supervisor feeds

## Directory Structure

```
control-plane/
├── cmd/
│   ├── server/main.go         # API server entry point
│   ├── migrate/main.go        # Database migration tool
│   └── seed/main.go           # Database seeding script
├── internal/
│   ├── config/                # Configuration management (Viper)
│   ├── db/                    # Database connection & helpers
│   ├── cache/                 # Redis caching layer
│   ├── auth/                  # JWT validation & middleware
│   ├── middleware/            # HTTP middleware (tenant, logging, rate limit)
│   ├── models/                # Data structures for requests/responses
│   ├── handlers/              # HTTP request handlers
│   ├── services/              # Business logic (future)
│   └── websocket/             # WebSocket hub
├── migrations/                # SQL migration files
├── go.mod & go.sum           # Go module files
├── Makefile                   # Build commands
└── .air.toml                  # Hot reload configuration
```

## Quick Start

### Prerequisites

- Go 1.22+
- PostgreSQL 16
- Redis 7
- Docker (optional, for services)

### Installation

```bash
make install
```

### Database Setup

```bash
# Run migrations
make migrate

# Seed with test data
make seed
```

### Run Server

```bash
# Development (with hot reload)
make run-dev

# Production
make run
```

Server starts on port 8200 by default (configurable via `CONTROL_PLANE_PORT`).

## API Endpoints

All endpoints require JWT authentication in `Authorization: Bearer <token>` header.

### Base URL
```
/api/v1
```

### Tenants
- `GET /tenants` - List all tenants (admin only)
- `POST /tenants` - Create tenant (admin only)
- `GET /tenants/:id` - Get tenant details
- `PUT /tenants/:id` - Update tenant
- `DELETE /tenants/:id` - Soft delete tenant

### Knowledge Base
- `GET /knowledge` - List knowledge entries
- `POST /knowledge` - Create knowledge entry
- `GET /knowledge/search?q=<query>` - Search knowledge
- `PUT /knowledge/:id` - Update entry
- `DELETE /knowledge/:id` - Delete entry

### Providers
- `GET /providers` - List providers
- `POST /providers` - Create provider
- `GET /providers/search?q=<query>` - Search providers
- `GET /providers/:pid` - Get provider details
- `PUT /providers/:pid` - Update provider

### Departments
- `GET /departments` - List departments
- `POST /departments` - Create department
- `GET /departments/:id` - Get department
- `PUT /departments/:id` - Update department

### Voice Personas
- `GET /personas` - List personas
- `POST /personas` - Create persona
- `GET /personas/:id` - Get persona
- `PUT /personas/:id` - Update persona

### Call Sessions
- `GET /sessions` - List call sessions
- `GET /sessions/:sid` - Get session details
- `GET /sessions/:sid/transcript` - Get call transcript
- `POST /sessions/:sid/supervisor-action` - Add supervisor action (whisper, pause, takeover)

### Usage & Metering
- `GET /usage` - Get current period usage
- `GET /usage/daily` - Get daily usage summaries
- `POST /usage/record` - Record usage event

### CSV Onboarding
- `POST /onboard/csv` - Upload CSV for bulk onboarding
- `GET /onboard/status` - Get onboarding status
- `POST /onboard/validate-csv` - Validate CSV format

### Feature Flags
- `GET /features` - List all feature flags
- `GET /features/:name` - Get feature flag
- `PUT /features/:name` - Update global flag (admin only)
- `PUT /features/:name/tenant` - Update tenant-specific flag (admin only)
- `GET /features/check?name=<name>` - Check if feature is enabled

### Audit & Compliance
- `GET /audit` - Get audit log (admin only)
- `GET /audit/phi` - Get PHI access log (admin only)
- `POST /audit/log` - Log audit entry
- `POST /audit/phi` - Log PHI access

### WebSocket
- `GET /ws/supervisor` - Real-time supervisor feed (WebSocket upgrade required)

### Health Check
- `GET /health` - Service health status (no auth required)

## Configuration

Environment variables:

```env
# Server
CONTROL_PLANE_PORT=8200
SERVER_ENVIRONMENT=development
SERVER_LOG_LEVEL=info
SERVER_SHUTDOWN_TIMEOUT=30

# Database
DB_HOST=localhost
DB_PORT=5432
DB_USER=vaya
DB_PASSWORD=vaya_dev_pass
DB_NAME=vaya
DB_SSLMODE=disable
DB_MAX_CONNS=25
DB_MIN_CONNS=5

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=
REDIS_DB=0
REDIS_TTL=3600

# Authentication
KEYCLOAK_URL=http://localhost:8080
AUTH_CLIENT_ID=vaya-control-plane
AUTH_CLIENT_SECRET=change-me
JWT_SECRET=change-me-in-production
JWT_EXPIRY=3600

# Feature Flags
FEATURE_CSV_ONBOARDING=true
FEATURE_SUPERVISOR_WS=true
FEATURE_AUDIT_LOG=true
FEATURE_PHI_TRACKING=true
```

## Database Schema

### Core Tables
- `tenants` - Tenant organizations
- `providers` - Doctors, staff members
- `departments` - Hospital departments
- `knowledge_entries` - FAQ/knowledge base
- `voice_personas` - AI voice configurations

### Operational Tables
- `call_sessions` - Call records
- `conversation_turns` - Call transcript
- `supervisor_actions` - Supervisor interventions

### Analytics Tables
- `usage_records` - Usage events
- `usage_daily_summaries` - Daily aggregates

### Compliance Tables
- `audit_log` - Audit trail
- `phi_access_log` - PHI access tracking
- `feature_flags` - Feature flag configuration

### RLS (Row-Level Security)
All tenant-scoped tables enforce RLS policies. Database context is set per request:

```go
db.SetTenantContext(ctx, pool, tenantID, userID, correlationID)
```

## Error Handling

All errors return structured JSON responses with correlation ID:

```json
{
  "error": "error message",
  "code": "ERROR_CODE",
  "correlation_id": "uuid"
}
```

HTTP Status Codes:
- `200 OK` - Success
- `201 Created` - Resource created
- `400 Bad Request` - Invalid input
- `401 Unauthorized` - Missing/invalid auth
- `403 Forbidden` - Insufficient permissions
- `404 Not Found` - Resource not found
- `409 Conflict` - Resource conflict
- `429 Too Many Requests` - Rate limit exceeded
- `500 Internal Server Error` - Server error
- `503 Service Unavailable` - Database/service down

## Rate Limiting

Per-tenant rate limiting (default 100 req/min):
- Configurable per subscription tier
- Tracked in Redis
- Returns `X-RateLimit-Limit` and `X-RateLimit-Remaining` headers

## Testing

```bash
# Run all tests
make test

# Verbose output
make test-v

# With coverage
make test-coverage
```

## Build

```bash
# Build all binaries
make build

# Outputs to bin/
# - bin/control-plane (server)
# - bin/migrate (migrations)
# - bin/seed (seeding)
```

## Development

### Hot Reload
```bash
make run-dev
```

Uses Air for automatic reload on file changes.

### Formatting & Linting
```bash
make fmt       # Format code
make lint      # Run linter
make vet       # Run vet
make check     # All checks (fmt, vet, lint, test)
```

## Migrations

Migrations use golang-migrate with SQL files in `migrations/`.

### Create New Migration
```bash
# Create migration file
migrate create -ext sql -dir migrations -seq description

# Edit 000XYZ_description.up.sql and 000XYZ_description.down.sql
```

### Apply Migrations
```bash
make migrate          # Apply pending
make migrate-down     # Rollback last
```

### Migration Tools
```go
go run ./cmd/migrate/main.go -cmd=up      # Apply migrations
go run ./cmd/migrate/main.go -cmd=down    # Rollback
go run ./cmd/migrate/main.go -cmd=version # Check version
go run ./cmd/migrate/main.go -cmd=force -v=<version>
```

## Security

### Authentication
- JWT tokens validated on protected routes
- Roles: `admin`, `supervisor`, `viewer`
- Tenant context enforced per request

### Database Security
- Parameterized queries only (no string concatenation)
- RLS policies on all tenant tables
- Correlation IDs for audit trail

### Data Privacy
- Structured logging with zap (no PII in logs)
- Feature flags for compliance features
- PHI access logging for HIPAA

## Deployment

### Docker
```bash
docker build -t vaya-control-plane .
docker run -p 8200:8200 \
  -e DB_HOST=postgres \
  -e REDIS_HOST=redis \
  vaya-control-plane
```

### Environment Variables
Set all config environment variables before startup.

### Health Checks
```bash
curl http://localhost:8200/health
```

## Contributing

- Follow Go conventions (goimports, gofmt)
- Add tests for new features
- Keep functions under 50 lines
- Use structured logging (zap)
- Document API changes

## License

Proprietary - Vaya AI Voice
