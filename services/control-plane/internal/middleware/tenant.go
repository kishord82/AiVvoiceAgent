package middleware

import (
	"net/http"

	"github.com/gin-gonic/gin"
	"github.com/vaya-voice/vaya/control-plane/internal/auth"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/jackc/pgx/v5/pgxpool"
)

// TenantMiddleware extracts tenant from JWT and sets DB context
func TenantMiddleware(pool *pgxpool.Pool) gin.HandlerFunc {
	return func(c *gin.Context) {
		claims, err := auth.GetClaims(c)
		if err != nil {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "unable to extract claims",
			})
			c.Abort()
			return
		}

		if claims.TenantID == "" {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "tenant_id not in claims",
			})
			c.Abort()
			return
		}

		// Get correlation ID from context (set by CorrelationMiddleware)
		correlationID, _ := c.Get("correlation_id")
		corrID := correlationID.(string)

		// Set database context for RLS policies
		if err := db.SetTenantContext(c.Request.Context(), pool, claims.TenantID, claims.UserID, corrID); err != nil {
			c.JSON(http.StatusInternalServerError, gin.H{
				"error": "failed to set tenant context",
			})
			c.Abort()
			return
		}

		// Store tenant and user in context for handlers
		c.Set("tenant_id", claims.TenantID)
		c.Set("user_id", claims.UserID)

		c.Next()
	}
}

// GetTenantID extracts tenant ID from gin context
func GetTenantID(c *gin.Context) (string, bool) {
	tenantID, exists := c.Get("tenant_id")
	if !exists {
		return "", false
	}
	return tenantID.(string), true
}

// GetUserID extracts user ID from gin context
func GetUserID(c *gin.Context) (string, bool) {
	userID, exists := c.Get("user_id")
	if !exists {
		return "", false
	}
	return userID.(string), true
}
