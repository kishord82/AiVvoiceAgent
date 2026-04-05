package cache

import (
	"context"
	"fmt"
	"sync"
	"time"

	"github.com/redis/go-redis/v9"
	"github.com/vaya-voice/vaya/control-plane/internal/config"
)

var (
	client *redis.Client
	once   sync.Once
)

func GetClient() (*redis.Client, error) {
	var err error
	once.Do(func() {
		cfg := config.Get()
		client = redis.NewClient(&redis.Options{
			Addr:     fmt.Sprintf("%s:%d", cfg.Redis.Host, cfg.Redis.Port),
			Password: cfg.Redis.Password,
			DB:       cfg.Redis.DB,
		})
		err = client.Ping(context.Background()).Err()
	})
	return client, err
}

func Close() error {
	if client != nil {
		return client.Close()
	}
	return nil
}

func Health(ctx context.Context) error {
	c, err := GetClient()
	if err != nil {
		return err
	}
	return c.Ping(ctx).Err()
}

// TenantKey generates a tenant-scoped cache key
func TenantKey(tenantID, key string) string {
	return fmt.Sprintf("tenant:%s:%s", tenantID, key)
}

// Get retrieves a value from cache
func Get(ctx context.Context, key string) (string, error) {
	c, err := GetClient()
	if err != nil {
		return "", err
	}
	return c.Get(ctx, key).Val(), nil
}

// Set stores a value in cache
func Set(ctx context.Context, key string, value interface{}, ttl time.Duration) error {
	c, err := GetClient()
	if err != nil {
		return err
	}
	return c.Set(ctx, key, value, ttl).Err()
}

// SetWithTenant stores a tenant-scoped value
func SetWithTenant(ctx context.Context, tenantID, key string, value interface{}, ttl time.Duration) error {
	return Set(ctx, TenantKey(tenantID, key), value, ttl)
}

// GetWithTenant retrieves a tenant-scoped value
func GetWithTenant(ctx context.Context, tenantID, key string) (string, error) {
	return Get(ctx, TenantKey(tenantID, key))
}

// Delete removes a value from cache
func Delete(ctx context.Context, key string) error {
	c, err := GetClient()
	if err != nil {
		return err
	}
	return c.Del(ctx, key).Err()
}

// DeleteWithTenant removes a tenant-scoped value
func DeleteWithTenant(ctx context.Context, tenantID, key string) error {
	return Delete(ctx, TenantKey(tenantID, key))
}

// Exists checks if a key exists
func Exists(ctx context.Context, key string) (bool, error) {
	c, err := GetClient()
	if err != nil {
		return false, err
	}
	n, err := c.Exists(ctx, key).Result()
	return n > 0, err
}

// SetNX sets a value only if key doesn't exist (for idempotency checks)
func SetNX(ctx context.Context, key string, value interface{}, ttl time.Duration) (bool, error) {
	c, err := GetClient()
	if err != nil {
		return false, err
	}
	return c.SetNX(ctx, key, value, ttl).Val(), nil
}

// Increment increments a counter
func Increment(ctx context.Context, key string) (int64, error) {
	c, err := GetClient()
	if err != nil {
		return 0, err
	}
	return c.Incr(ctx, key).Val(), nil
}

// IncrementBy increments a counter by amount
func IncrementBy(ctx context.Context, key string, amount int64) (int64, error) {
	c, err := GetClient()
	if err != nil {
		return 0, err
	}
	return c.IncrBy(ctx, key, amount).Val(), nil
}

// GetTTL gets the remaining TTL of a key
func GetTTL(ctx context.Context, key string) (time.Duration, error) {
	c, err := GetClient()
	if err != nil {
		return 0, err
	}
	return c.TTL(ctx, key).Val(), nil
}

// InvalidatePattern deletes all keys matching a pattern
func InvalidatePattern(ctx context.Context, pattern string) error {
	c, err := GetClient()
	if err != nil {
		return err
	}
	var cursor uint64
	for {
		keys, newCursor, err := c.Scan(ctx, cursor, pattern, 100).Result()
		if err != nil {
			return err
		}
		if len(keys) > 0 {
			if err := c.Del(ctx, keys...).Err(); err != nil {
				return err
			}
		}
		cursor = newCursor
		if cursor == 0 {
			break
		}
	}
	return nil
}

// InvalidateTenant invalidates all cache for a tenant
func InvalidateTenant(ctx context.Context, tenantID string) error {
	return InvalidatePattern(ctx, TenantKey(tenantID, "*"))
}
