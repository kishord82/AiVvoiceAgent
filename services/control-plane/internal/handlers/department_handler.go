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

type DepartmentHandler struct {
	pool *pgxpool.Pool
}

func NewDepartmentHandler(pool *pgxpool.Pool) *DepartmentHandler {
	return &DepartmentHandler{pool: pool}
}

// ListDepartments returns paginated list of departments for tenant
func (h *DepartmentHandler) ListDepartments(c *gin.Context) {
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
		`SELECT id, tenant_id, name, head_provider_id, status, created_at, updated_at
		 FROM departments WHERE tenant_id = $1 ORDER BY name ASC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query departments")
		return
	}
	defer rows.Close()

	var departments []models.Department
	for rows.Next() {
		var d models.Department
		if err := rows.Scan(&d.ID, &d.TenantID, &d.Name, &d.HeadProviderID, &d.Status, &d.CreatedAt, &d.UpdatedAt); err != nil {
			RespondInternalError(c, "failed to scan department")
			return
		}
		departments = append(departments, d)
	}

	var total int64
	if err := db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM departments WHERE tenant_id = $1`, tenantID).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.DepartmentListResponse{
		Departments: departments,
		Total:       total,
		Limit:       limit,
		Offset:      offset,
	})
}

// GetDepartment returns a single department
func (h *DepartmentHandler) GetDepartment(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	deptID := c.Param("id")

	var d models.Department
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, name, head_provider_id, status, created_at, updated_at
		 FROM departments WHERE id = $1 AND tenant_id = $2`,
		deptID, tenantID,
	).Scan(&d.ID, &d.TenantID, &d.Name, &d.HeadProviderID, &d.Status, &d.CreatedAt, &d.UpdatedAt)

	if err != nil {
		RespondNotFound(c, "department not found")
		return
	}

	c.JSON(http.StatusOK, d)
}

// CreateDepartment creates a new department
func (h *DepartmentHandler) CreateDepartment(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	var req models.DepartmentCreateRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	id := uuid.New().String()
	status := "active"

	err := db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		_, err := h.pool.Exec(
			c.Request.Context(),
			`INSERT INTO departments (id, tenant_id, name, head_provider_id, status, created_at, updated_at)
			 VALUES ($1, $2, $3, $4, $5, NOW(), NOW())`,
			id, tenantID, req.Name, req.HeadProviderID, status,
		)
		return err
	})

	if err != nil {
		RespondInternalError(c, "failed to create department")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"id":   id,
		"name": req.Name,
		"status": status,
	})
}

// UpdateDepartment updates a department
func (h *DepartmentHandler) UpdateDepartment(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	deptID := c.Param("id")

	var req models.DepartmentUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	query := `UPDATE departments SET updated_at = NOW()`
	args := []interface{}{tenantID, deptID}
	argNum := 3

	if req.Name != nil {
		query += ", name = $" + strconv.Itoa(argNum)
		args = append(args, *req.Name)
		argNum++
	}
	if req.HeadProviderID != nil {
		query += ", head_provider_id = $" + strconv.Itoa(argNum)
		args = append(args, *req.HeadProviderID)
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
		RespondInternalError(c, "failed to update department")
		return
	}

	c.JSON(http.StatusOK, gin.H{"message": "department updated"})
}
