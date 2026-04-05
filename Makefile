.PHONY: help dev docker-up docker-down migrate migrate-down seed test lint fmt build clean

# ============================================================
# Vaya — AI Voice Operations Platform
# ============================================================

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------- Docker ----------
docker-up: ## Start all infrastructure services
	docker compose -f docker/docker-compose.yml up -d

docker-down: ## Stop all infrastructure services
	docker compose -f docker/docker-compose.yml down

docker-logs: ## Tail infrastructure logs
	docker compose -f docker/docker-compose.yml logs -f

# ---------- Database ----------
migrate: ## Run pending DB migrations
	cd services/control-plane && go run cmd/migrate/main.go up

migrate-down: ## Rollback last migration
	cd services/control-plane && go run cmd/migrate/main.go down

seed: ## Seed test data
	cd services/control-plane && go run cmd/seed/main.go

psql: ## Open psql shell
	docker exec -it vaya-postgres psql -U vaya -d vaya

redis-cli: ## Open redis-cli shell
	docker exec -it vaya-redis redis-cli

# ---------- Development ----------
dev: ## Start all services in dev mode
	$(MAKE) dev-voice & $(MAKE) dev-control & $(MAKE) dev-dashboard & wait

dev-voice: ## Start voice pipeline (Python)
	cd services/voice-pipeline && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8100

dev-control: ## Start control plane (Go)
	cd services/control-plane && air

dev-dashboard: ## Start dashboard (Next.js)
	cd services/dashboard && npm run dev

# ---------- Testing ----------
test: ## Run all tests
	$(MAKE) test-voice && $(MAKE) test-control && $(MAKE) test-dashboard

test-voice: ## Run voice pipeline tests
	cd services/voice-pipeline && python -m pytest tests/ -v

test-control: ## Run control plane tests
	cd services/control-plane && go test ./... -v

test-dashboard: ## Run dashboard tests
	cd services/dashboard && npm test

test-coverage: ## Run tests with coverage
	cd services/voice-pipeline && python -m pytest tests/ --cov=app --cov-report=html
	cd services/control-plane && go test ./... -coverprofile=coverage.out

# ---------- Lint & Format ----------
lint: ## Run all linters
	cd services/voice-pipeline && python -m ruff check .
	cd services/control-plane && golangci-lint run ./...
	cd services/dashboard && npm run lint

fmt: ## Format all code
	cd services/voice-pipeline && python -m ruff format .
	cd services/control-plane && goimports -w . && gofmt -w .
	cd services/dashboard && npm run format

# ---------- Build ----------
build: ## Build all services
	cd services/control-plane && go build -o ../../bin/control-plane ./cmd/server
	cd services/dashboard && npm run build

clean: ## Remove build artifacts
	rm -rf bin/ coverage/ htmlcov/ .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
