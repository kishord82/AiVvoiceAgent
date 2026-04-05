package middleware

import (
	"fmt"
	"time"

	"github.com/gin-gonic/gin"
	"go.uber.org/zap"
)

// LoggingMiddleware logs HTTP requests with structured logging
func LoggingMiddleware(logger *zap.Logger) gin.HandlerFunc {
	return func(c *gin.Context) {
		startTime := time.Now()
		path := c.Request.URL.Path
		method := c.Request.Method
		query := c.Request.URL.RawQuery

		// Call the next handler
		c.Next()

		// After request
		duration := time.Since(startTime)
		statusCode := c.Writer.Status()
		tenantID, _ := GetTenantID(c)
		correlationID := GetCorrelationID(c)

		// Log with structured fields
		logger.Info(
			fmt.Sprintf("%s %s", method, path),
			zap.Int("status", statusCode),
			zap.String("method", method),
			zap.String("path", path),
			zap.String("query", query),
			zap.Duration("duration", duration),
			zap.String("tenant_id", tenantID),
			zap.String("correlation_id", correlationID),
			zap.Int("response_size", c.Writer.Size()),
		)
	}
}

// RequestIDMiddleware is an alias for CorrelationMiddleware
func RequestIDMiddleware() gin.HandlerFunc {
	return CorrelationMiddleware()
}
