package auth

import (
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
)

const (
	BearerScheme = "Bearer"
	ContextKey   = "claims"
)

// AuthMiddleware validates JWT tokens from Authorization header
func AuthMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		authHeader := c.GetHeader("Authorization")
		if authHeader == "" {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "missing authorization header",
			})
			c.Abort()
			return
		}

		parts := strings.SplitN(authHeader, " ", 2)
		if len(parts) != 2 || parts[0] != BearerScheme {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "invalid authorization header format",
			})
			c.Abort()
			return
		}

		claims, err := ValidateToken(parts[1])
		if err != nil {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "invalid token: " + err.Error(),
			})
			c.Abort()
			return
		}

		c.Set(ContextKey, claims)
		c.Next()
	}
}

// RequireRole middleware checks if user has a specific role
func RequireRole(requiredRole string) gin.HandlerFunc {
	return func(c *gin.Context) {
		claimsInterface, exists := c.Get(ContextKey)
		if !exists {
			c.JSON(http.StatusUnauthorized, gin.H{
				"error": "no claims in context",
			})
			c.Abort()
			return
		}

		claims, ok := claimsInterface.(*Claims)
		if !ok {
			c.JSON(http.StatusInternalServerError, gin.H{
				"error": "invalid claims type",
			})
			c.Abort()
			return
		}

		if !claims.HasRole(requiredRole) {
			c.JSON(http.StatusForbidden, gin.H{
				"error": "insufficient permissions",
			})
			c.Abort()
			return
		}

		c.Next()
	}
}

// GetClaims extracts claims from gin context
func GetClaims(c *gin.Context) (*Claims, error) {
	claimsInterface, exists := c.Get(ContextKey)
	if !exists {
		return nil, ErrNoClaims
	}

	claims, ok := claimsInterface.(*Claims)
	if !ok {
		return nil, ErrInvalidClaims
	}

	return claims, nil
}
