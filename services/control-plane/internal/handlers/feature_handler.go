package handlers

import (
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/auth"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type FeatureHandler struct {
	pool *pgxpool.Pool
}

func NewFeatureHandler(pool *pgxpool.Pool) *FeatureHandler {
	return &FeatureHandler{pool: pool}
}

// ListFeatureFlags returns all feature flags
func (h *FeatureHandler) ListFeatureFlags(c *gin.Context) {
	limit := 100
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 500 {
			limit = parsed
		}
	}
	if o := c.Query("offset"); o != "" {
		if parsed, err := strconv.Atoi(o); err == nil && parsed >= 0 {
			offset = parsed
		}
	}

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, name, description, enabled, global_enabled, tenant_id, created_at, updated_at
		 FROM feature_flags ORDER BY name ASC LIMIT $1 OFFSET $2`,
		limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query feature flags")
		return
	}
	defer rows.Close()

	var flags []models.FeatureFlag
	for rows.Next() {
		var f models.FeatureFlag
		if err := rows.Scan(&f.ID, &f.Name, &f.Description, &f.Enabled, &f.GlobalEnabled, &f.TenantID, &f.CreatedAt, &f.UpdatedAt); err != nil {
			continue
		}
		flags = append(flags, f)
	}

	var total int64
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COUNT(*) FROM feature_flags`,
	).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.FeatureFlagListResponse{
		Flags: flags,
		Total: total,
	})
}

// GetFeatureFlag returns a single feature flag
func (h *FeatureHandler) GetFeatureFlag(c *gin.Context) {
	name := c.Param("name")

	var f models.FeatureFlag
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, name, description, enabled, global_enabled, tenant_id, created_at, updated_at
		 FROM feature_flags WHERE name = $1`,
		name,
	).Scan(&f.ID, &f.Name, &f.Description, &f.Enabled, &f.GlobalEnabled, &f.TenantID, &f.CreatedAt, &f.UpdatedAt)

	if err != nil {
		RespondNotFound(c, "feature flag not found")
		return
	}

	c.JSON(http.StatusOK, f)
}

// UpdateFeatureFlag updates a feature flag (admin only)
func (h *FeatureHandler) UpdateFeatureFlag(c *gin.Context) {
	claims, err := auth.GetClaims(c)
	if err != nil || !claims.IsAdmin() {
		RespondForbidden(c, "feature flag update denied")
		return
	}

	flagName := c.Param("name")
	var req models.FeatureFlagUpdateRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	// Update global flag
	_, err = h.pool.Exec(
		c.Request.Context(),
		`UPDATE feature_flags SET enabled = $1, updated_at = NOW() WHERE name = $2 AND tenant_id IS NULL`,
		req.Enabled, flagName,
	)

	if err != nil {
		RespondInternalError(c, "failed to update feature flag")
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"message": "feature flag updated",
		"name":    flagName,
		"enabled": req.Enabled,
	})
}

// UpdateTenantFeatureFlag updates a feature flag for a specific tenant
func (h *FeatureHandler) UpdateTenantFeatureFlag(c *gin.Context) {
	claims, err := auth.GetClaims(c)
	if err != nil || !claims.IsAdmin() {
		RespondForbidden(c, "feature flag update denied")
		return
	}

	tenantID, _ := middleware.GetTenantID(c)
	flagName := c.Param("name")

	var req models.FeatureFlagUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	// Insert or update tenant-specific flag
	_, err = h.pool.Exec(
		c.Request.Context(),
		`INSERT INTO feature_flags (id, name, description, enabled, global_enabled, tenant_id, created_at, updated_at)
		 VALUES (gen_random_uuid(), $1, '', $2, false, $3, NOW(), NOW())
		 ON CONFLICT (name, tenant_id) DO UPDATE SET enabled = $2, updated_at = NOW()`,
		flagName, req.Enabled, tenantID,
	)

	if err != nil {
		RespondInternalError(c, "failed to update tenant feature flag")
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"message": "tenant feature flag updated",
		"name":    flagName,
		"enabled": req.Enabled,
	})
}

// CheckFeatureFlag checks if a feature is enabled for tenant
func (h *FeatureHandler) CheckFeatureFlag(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	flagName := c.Query("name")

	if flagName == "" {
		RespondBadRequest(c, "missing flag name")
		return
	}

	// Check tenant-specific flag first, then global
	var enabled bool
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COALESCE(
			(SELECT enabled FROM feature_flags WHERE name = $1 AND tenant_id = $2 LIMIT 1),
			(SELECT enabled FROM feature_flags WHERE name = $1 AND tenant_id IS NULL LIMIT 1),
			false
		)`,
		flagName, tenantID,
	).Scan(&enabled)

	if err != nil {
		enabled = false
	}

	c.JSON(http.StatusOK, models.FeatureFlagCheckResponse{
		Name:    flagName,
		Enabled: enabled,
	})
}
