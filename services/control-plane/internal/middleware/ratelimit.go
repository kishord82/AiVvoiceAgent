package middleware

import (
	"context"
	"fmt"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/vaya-voice/vaya/control-plane/internal/cache"
)

const (
	// Default limits per subscription tier (requests per minute)
	DefaultRateLimit = 100
	PremiumRateLimit = 500
	EnterpriseLimit  = 5000
)

type RateLimiter struct {
	defaultLimit int
}

// NewRateLimiter creates a new rate limiter
func NewRateLimiter(defaultLimit int) *RateLimiter {
	return &RateLimiter{
		defaultLimit: defaultLimit,
	}
}

// RateLimitMiddleware implements token bucket rate limiting
func (rl *RateLimiter) RateLimitMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		tenantID, exists := GetTenantID(c)
		if !exists {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "tenant_id not in context",
			})
			c.Abort()
			return
		}

		// Get the rate limit for tenant (from DB tier, default: 100 req/min)
		limit := rl.defaultLimit
		key := fmt.Sprintf("ratelimit:%s", tenantID)

		// Check and increment counter
		count, err := cache.Increment(c.Request.Context(), key)
		if err != nil {
			// If cache is unavailable, allow request but log
			c.Next()
			return
		}

		// Set TTL to 1 minute on first request
		if count == 1 {
			_ = cache.Set(context.Background(), key, count, 1*time.Minute)
		}

		// Check if over limit
		if int(count) > limit {
			c.JSON(http.StatusTooManyRequests, gin.H{
				"error": "rate limit exceeded",
				"limit": limit,
			})
			c.Abort()
			return
		}

		c.Header("X-RateLimit-Limit", fmt.Sprintf("%d", limit))
		c.Header("X-RateLimit-Remaining", fmt.Sprintf("%d", limit-int(count)))

		c.Next()
	}
}

// BypassRateLimit skips rate limiting for specific routes
func BypassRateLimit() gin.HandlerFunc {
	return func(c *gin.Context) {
		// Explicitly allowed for public endpoints (health, etc.)
		c.Next()
	}
}
