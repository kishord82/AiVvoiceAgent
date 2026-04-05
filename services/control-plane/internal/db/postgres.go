package db

import (
	"context"
	"fmt"
	"sync"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/config"
	"go.uber.org/zap"
)

var (
	pool     *pgxpool.Pool
	poolOnce sync.Once
)

func GetPool() (*pgxpool.Pool, error) {
	var err error
	poolOnce.Do(func() {
		cfg := config.Get()
		pool, err = pgxpool.New(context.Background(), cfg.Database.ConnString())
	})
	return pool, err
}

func Close() error {
	if pool != nil {
		pool.Close()
	}
	return nil
}

func Health(ctx context.Context) error {
	p, err := GetPool()
	if err != nil {
		return err
	}
	return p.Ping(ctx)
}

// SetTenantContext sets the tenant and user context for RLS policies
func SetTenantContext(ctx context.Context, pool *pgxpool.Pool, tenantID, userID, correlationID string) error {
	if _, err := pool.Exec(ctx, "SET LOCAL app.current_tenant = $1", tenantID); err != nil {
		return fmt.Errorf("failed to set tenant context: %w", err)
	}
	if _, err := pool.Exec(ctx, "SET LOCAL app.current_user = $1", userID); err != nil {
		return fmt.Errorf("failed to set user context: %w", err)
	}
	if _, err := pool.Exec(ctx, "SET LOCAL app.correlation_id = $1", correlationID); err != nil {
		return fmt.Errorf("failed to set correlation_id context: %w", err)
	}
	return nil
}

// WithTransaction wraps a transaction with auto-rollback on error
func WithTransaction(ctx context.Context, pool *pgxpool.Pool, fn func(pgx.Tx) error) error {
	tx, err := pool.Begin(ctx)
	if err != nil {
		return fmt.Errorf("failed to begin transaction: %w", err)
	}
	defer func() {
		if err := tx.Rollback(ctx); err != nil && err != pgx.ErrTxClosed {
			// Log rollback error but don't fail
		}
	}()

	if err := fn(tx); err != nil {
		return err
	}

	if err := tx.Commit(ctx); err != nil {
		return fmt.Errorf("failed to commit transaction: %w", err)
	}
	return nil
}

// Query executes a query and returns rows
func Query(ctx context.Context, pool *pgxpool.Pool, query string, args ...interface{}) (pgx.Rows, error) {
	return pool.Query(ctx, query, args...)
}

// QueryRow executes a query that returns a single row
func QueryRow(ctx context.Context, pool *pgxpool.Pool, query string, args ...interface{}) pgx.Row {
	return pool.QueryRow(ctx, query, args...)
}

// Exec executes a command
func Exec(ctx context.Context, pool *pgxpool.Pool, query string, args ...interface{}) (int64, error) {
	tag, err := pool.Exec(ctx, query, args...)
	if err != nil {
		return 0, err
	}
	return tag.RowsAffected(), nil
}

// QueryRowWithContext wraps pgx.Row with context
type QueryRowWithContext struct {
	row pgx.Row
}

func (q *QueryRowWithContext) Scan(dest ...interface{}) error {
	return q.row.Scan(dest...)
}

func NewQueryRowWithContext(row pgx.Row) *QueryRowWithContext {
	return &QueryRowWithContext{row: row}
}

// DBLogger logs database operations using pgx v5 tracelog interface
type DBLogger struct {
	logger *zap.Logger
}

func NewDBLogger(logger *zap.Logger) *DBLogger {
	return &DBLogger{logger: logger}
}

func (d *DBLogger) Log(ctx context.Context, msg string, data map[string]interface{}) {
	d.logger.Debug(msg, zap.Any("data", data))
}
