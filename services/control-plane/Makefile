.PHONY: help install run run-migrate run-seed test clean build

help:
	@echo "Vaya Control Plane - Make Commands"
	@echo "===================================="
	@echo "make install      - Install dependencies"
	@echo "make run          - Run the API server"
	@echo "make migrate      - Run database migrations (up)"
	@echo "make migrate-down - Rollback last migration"
	@echo "make seed         - Seed database with test data"
	@echo "make build        - Build binaries to bin/"
	@echo "make clean        - Remove bin/ and .air"
	@echo "make test         - Run tests"
	@echo "make fmt          - Format code"
	@echo "make lint         - Run linter"

install:
	go mod tidy
	go mod download

run:
	go run ./cmd/server/main.go

run-dev:
	air

migrate:
	go run ./cmd/migrate/main.go -cmd=up

migrate-down:
	go run ./cmd/migrate/main.go -cmd=down

seed:
	go run ./cmd/seed/main.go

build:
	@mkdir -p bin
	go build -o bin/control-plane ./cmd/server
	go build -o bin/migrate ./cmd/migrate
	go build -o bin/seed ./cmd/seed

clean:
	rm -rf bin/
	rm -rf .air

test:
	go test ./...

test-v:
	go test -v ./...

test-coverage:
	go test -coverprofile=coverage.out ./...
	go tool cover -html=coverage.out

fmt:
	goimports -w ./
	go fmt ./...

lint:
	golangci-lint run ./...

vet:
	go vet ./...

deps-graph:
	go mod graph

check: fmt vet lint test
	@echo "All checks passed!"
