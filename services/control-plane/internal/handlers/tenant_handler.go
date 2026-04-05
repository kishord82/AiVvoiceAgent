package handlers

import (
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type TenantHandler struct {
	pool *pgxpool.Pool
}

func NewTenantHandler(pool *pgxpool.Pool) *TenantHandler {
	return &TenantHandler{pool: pool}
}

// ListTenants returns paginated list of all tenants (admin only)
func (h *TenantHandler) ListTenants(c *gin.Context) {
	limit := 20
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 100 {
			limit = parsed
		}
	}
	if o := c.Query("offset"); o != "" {
		if parsed, err := strconv.Atoi(o); err == nil && parsed >= 0 {
			offset = parsed
		}
	}

	// Query tenants
	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, name, type, subscription_tier, status, created_at, updated_at FROM tenants
		 WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT $1 OFFSET $2`,
		limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query tenants")
		return
	}
	defer rows.Close()

	var tenants []models.Tenant
	for rows.Next() {
		var t models.Tenant
		if err := rows.Scan(&t.ID, &t.Name, &t.Type, &t.SubscriptionTier, &t.Status, &t.CreatedAt, &t.UpdatedAt); err != nil {
			RespondInternalError(c, "failed to scan tenant row")
			return
		}
		tenants = append(tenants, t)
	}

	// Get total count
	var total int64
	if err := db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM tenants WHERE deleted_at IS NULL`).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.TenantListResponse{
		Tenants: tenants,
		Total:   total,
		Limit:   limit,
		Offset:  offset,
	})
}

// GetTenant returns a single tenant by ID
func (h *TenantHandler) GetTenant(c *gin.Context) {
	tenantID := c.Param("id")
	contextTenantID, _ := middleware.GetTenantID(c)

	// Verify tenant can only see their own data (unless admin)
	if tenantID != contextTenantID {
		RespondForbidden(c, "cannot access other tenant's data")
		return
	}

	var t models.Tenant
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, name, type, subscription_tier, status, created_at, updated_at FROM tenants
		 WHERE id = $1 AND deleted_at IS NULL`,
		tenantID,
	).Scan(&t.ID, &t.Name, &t.Type, &t.SubscriptionTier, &t.Status, &t.CreatedAt, &t.UpdatedAt)

	if err != nil {
		RespondNotFound(c, "tenant not found")
		return
	}

	c.JSON(http.StatusOK, t)
}

// CreateTenant creates a new tenant
func (h *TenantHandler) CreateTenant(c *gin.Context) {
	var req models.TenantCreateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	id := uuid.New().String()
	status := "active"

	err := db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		_, err := h.pool.Exec(
			c.Request.Context(),
			`INSERT INTO tenants (id, name, type, subscription_tier, status, config, created_at, updated_at)
			 VALUES ($1, $2, $3, $4, $5, $6, NOW(), NOW())`,
			id, req.Name, req.Type, req.SubscriptionTier, status, req.Config,
		)
		return err
	})

	if err != nil {
		RespondInternalError(c, "failed to create tenant")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"id":                 id,
		"name":               req.Name,
		"type":               req.Type,
		"subscription_tier": req.SubscriptionTier,
		"status":            status,
	})
}

// UpdateTenant updates a tenant
func (h *TenantHandler) UpdateTenant(c *gin.Context) {
	tenantID := c.Param("id")
	contextTenantID, _ := middleware.GetTenantID(c)

	if tenantID != contextTenantID {
		RespondForbidden(c, "cannot update other tenant's data")
		return
	}

	var req models.TenantUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	// Build dynamic update query
	query := `UPDATE tenants SET updated_at = NOW()`
	args := []interface{}{tenantID}
	argNum := 2

	if req.Name != nil {
		query += ", name = $" + strconv.Itoa(argNum)
		args = append(args, *req.Name)
		argNum++
	}
	if req.SubscriptionTier != nil {
		query += ", subscription_tier = $" + strconv.Itoa(argNum)
		args = append(args, *req.SubscriptionTier)
		argNum++
	}
	if req.Status != nil {
		query += ", status = $" + strconv.Itoa(argNum)
		args = append(args, *req.Status)
		argNum++
	}
	if req.Config != nil {
		query += ", config = $" + strconv.Itoa(argNum)
		args = append(args, req.Config)
		argNum++
	}

	query += " WHERE id = $1 AND deleted_at IS NULL"

	_, err := h.pool.Exec(c.Request.Context(), query, args...)
	if err != nil {
		RespondInternalError(c, "failed to update tenant")
		return
	}

	c.JSON(http.StatusOK, gin.H{"message": "tenant updated"})
}

// DeleteTenant soft-deletes a tenant
func (h *TenantHandler) DeleteTenant(c *gin.Context) {
	tenantID := c.Param("id")
	contextTenantID, _ := middleware.GetTenantID(c)

	if tenantID != contextTenantID {
		RespondForbidden(c, "cannot delete other tenant's data")
		return
	}

	_, err := h.pool.Exec(
		c.Request.Context(),
		`UPDATE tenants SET deleted_at = NOW(), updated_at = NOW() WHERE id = $1`,
		tenantID,
	)

	if err != nil {
		RespondInternalError(c, "failed to delete tenant")
		return
	}

	c.JSON(http.StatusOK, gin.H{"message": "tenant deleted"})
}
