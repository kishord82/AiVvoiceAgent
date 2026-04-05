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

type ProviderHandler struct {
	pool *pgxpool.Pool
}

func NewProviderHandler(pool *pgxpool.Pool) *ProviderHandler {
	return &ProviderHandler{pool: pool}
}

// ListProviders returns paginated list of providers for tenant
func (h *ProviderHandler) ListProviders(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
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

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, name, title, department, phone, email, status, created_at, updated_at
		 FROM providers WHERE tenant_id = $1 AND status != 'deleted' ORDER BY name ASC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query providers")
		return
	}
	defer rows.Close()

	var providers []models.Provider
	for rows.Next() {
		var p models.Provider
		if err := rows.Scan(&p.ID, &p.TenantID, &p.Name, &p.Title, &p.Department, &p.Phone, &p.Email, &p.Status, &p.CreatedAt, &p.UpdatedAt); err != nil {
			RespondInternalError(c, "failed to scan provider")
			return
		}
		providers = append(providers, p)
	}

	var total int64
	if err := db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM providers WHERE tenant_id = $1 AND status != 'deleted'`, tenantID).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.ProviderListResponse{
		Providers: providers,
		Total:     total,
		Limit:     limit,
		Offset:    offset,
	})
}

// GetProvider returns a single provider
func (h *ProviderHandler) GetProvider(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	providerID := c.Param("pid")

	var p models.Provider
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, name, title, department, phone, email, status, created_at, updated_at
		 FROM providers WHERE id = $1 AND tenant_id = $2`,
		providerID, tenantID,
	).Scan(&p.ID, &p.TenantID, &p.Name, &p.Title, &p.Department, &p.Phone, &p.Email, &p.Status, &p.CreatedAt, &p.UpdatedAt)

	if err != nil {
		RespondNotFound(c, "provider not found")
		return
	}

	c.JSON(http.StatusOK, p)
}

// CreateProvider creates a new provider
func (h *ProviderHandler) CreateProvider(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	var req models.ProviderCreateRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	id := uuid.New().String()
	status := "active"

	err := db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		_, err := h.pool.Exec(
			c.Request.Context(),
			`INSERT INTO providers (id, tenant_id, name, title, department, phone, email, phonetic_alias, status, created_at, updated_at)
			 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, NOW(), NOW())`,
			id, tenantID, req.Name, req.Title, req.Department, req.Phone, req.Email, req.PhoneticAlias, status,
		)
		return err
	})

	if err != nil {
		RespondInternalError(c, "failed to create provider")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"id":        id,
		"name":      req.Name,
		"title":     req.Title,
		"department": req.Department,
		"status":    status,
	})
}

// UpdateProvider updates a provider
func (h *ProviderHandler) UpdateProvider(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	providerID := c.Param("pid")

	var req models.ProviderUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	query := `UPDATE providers SET updated_at = NOW()`
	args := []interface{}{tenantID, providerID}
	argNum := 3

	if req.Name != nil {
		query += ", name = $" + strconv.Itoa(argNum)
		args = append(args, *req.Name)
		argNum++
	}
	if req.Title != nil {
		query += ", title = $" + strconv.Itoa(argNum)
		args = append(args, *req.Title)
		argNum++
	}
	if req.Department != nil {
		query += ", department = $" + strconv.Itoa(argNum)
		args = append(args, *req.Department)
		argNum++
	}
	if req.Phone != nil {
		query += ", phone = $" + strconv.Itoa(argNum)
		args = append(args, *req.Phone)
		argNum++
	}
	if req.Email != nil {
		query += ", email = $" + strconv.Itoa(argNum)
		args = append(args, *req.Email)
		argNum++
	}
	if req.PhoneticAlias != nil {
		query += ", phonetic_alias = $" + strconv.Itoa(argNum)
		args = append(args, *req.PhoneticAlias)
		argNum++
	}
	if req.Status != nil {
		query += ", status = $" + strconv.Itoa(argNum)
		args = append(args, *req.Status)
		argNum++
	}

	query += " WHERE id = $2 AND tenant_id = $1"

	_, err := h.pool.Exec(c.Request.Context(), query, args...)
	if err != nil {
		RespondInternalError(c, "failed to update provider")
		return
	}

	c.JSON(http.StatusOK, gin.H{"message": "provider updated"})
}

// SearchProviders searches providers by name
func (h *ProviderHandler) SearchProviders(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	query := c.Query("q")
	limit := 20

	if query == "" {
		RespondBadRequest(c, "missing search query")
		return
	}

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 100 {
			limit = parsed
		}
	}

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, name, title, department, phone, email, status, created_at, updated_at
		 FROM providers WHERE tenant_id = $1 AND name ILIKE $2
		 ORDER BY name ASC LIMIT $3`,
		tenantID, "%"+query+"%", limit,
	)
	if err != nil {
		RespondInternalError(c, "failed to search providers")
		return
	}
	defer rows.Close()

	var providers []models.Provider
	for rows.Next() {
		var p models.Provider
		if err := rows.Scan(&p.ID, &p.TenantID, &p.Name, &p.Title, &p.Department, &p.Phone, &p.Email, &p.Status, &p.CreatedAt, &p.UpdatedAt); err != nil {
			continue
		}
		providers = append(providers, p)
	}

	c.JSON(http.StatusOK, gin.H{
		"providers": providers,
		"query":     query,
		"count":     len(providers),
	})
}
