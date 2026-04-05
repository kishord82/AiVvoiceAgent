package handlers

import (
	"bytes"
	"encoding/csv"
	"fmt"
	"io"
	"net/http"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
)

type OnboardingHandler struct {
	pool *pgxpool.Pool
}

func NewOnboardingHandler(pool *pgxpool.Pool) *OnboardingHandler {
	return &OnboardingHandler{pool: pool}
}

// UploadCSV handles CSV upload for bulk onboarding
func (h *OnboardingHandler) UploadCSV(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)

	file, err := c.FormFile("file")
	if err != nil {
		RespondBadRequest(c, "no file provided")
		return
	}

	if file.Size > 5*1024*1024 { // 5MB max
		RespondBadRequest(c, "file too large (max 5MB)")
		return
	}

	src, err := file.Open()
	if err != nil {
		RespondInternalError(c, "failed to open file")
		return
	}
	defer src.Close()

	// Read and parse CSV
	reader := csv.NewReader(src)
	records, err := reader.ReadAll()
	if err != nil {
		RespondBadRequest(c, "failed to parse CSV: "+err.Error())
		return
	}

	if len(records) < 2 {
		RespondBadRequest(c, "CSV must have header and at least one row")
		return
	}

	headers := records[0]
	var providerCount, deptCount, knowledgeCount int
	providerMap := make(map[string]string) // name -> id

	// Process rows in transaction
	err = db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		for i := 1; i < len(records); i++ {
			if len(records[i]) < len(headers) {
				continue // Skip malformed rows
			}

			rowMap := make(map[string]string)
			for j, header := range headers {
				if j < len(records[i]) {
					rowMap[header] = records[i][j]
				}
			}

			// Insert provider if name is provided
			if name, ok := rowMap["provider_name"]; ok && name != "" {
				providerID := uuid.New().String()
				title := rowMap["provider_title"]
				dept := rowMap["department"]
				phone := rowMap["phone"]
				email := rowMap["email"]

				_, err := h.pool.Exec(
					c.Request.Context(),
					`INSERT INTO providers (id, tenant_id, name, title, department, phone, email, status, created_at, updated_at)
					 VALUES ($1, $2, $3, $4, $5, $6, $7, 'active', NOW(), NOW())
					 ON CONFLICT (tenant_id, name) DO NOTHING`,
					providerID, tenantID, name, title, dept, phone, email,
				)
				if err == nil {
					providerMap[name] = providerID
					providerCount++
				}

				// Insert department if provided
				if dept != "" {
					_, err := h.pool.Exec(
						c.Request.Context(),
						`INSERT INTO departments (id, tenant_id, name, head_provider_id, status, created_at, updated_at)
						 VALUES ($1, $2, $3, $4, 'active', NOW(), NOW())
						 ON CONFLICT (tenant_id, name) DO NOTHING`,
						uuid.New().String(), tenantID, dept, providerID,
					)
					if err == nil {
						deptCount++
					}
				}
			}

			// Insert knowledge entry if provided
			if intent, ok := rowMap["knowledge_intent"]; ok && intent != "" {
				_, err := h.pool.Exec(
					c.Request.Context(),
					`INSERT INTO knowledge_entries (id, tenant_id, category, intent, question, answer, confidence, created_at, updated_at)
					 VALUES ($1, $2, $3, $4, $5, $6, 0.8, NOW(), NOW())
					 ON CONFLICT (tenant_id, intent) DO NOTHING`,
					uuid.New().String(), tenantID,
					rowMap["knowledge_category"],
					intent,
					rowMap["knowledge_question"],
					rowMap["knowledge_answer"],
				)
				if err == nil {
					knowledgeCount++
				}
			}
		}
		return nil
	})

	if err != nil {
		RespondInternalError(c, "failed to process CSV: "+err.Error())
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"message":           "CSV onboarding completed",
		"providers_created": providerCount,
		"departments_created": deptCount,
		"knowledge_entries_created": knowledgeCount,
	})
}

// GetOnboardStatus returns the onboarding status for a tenant
func (h *OnboardingHandler) GetOnboardStatus(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)

	var providerCount, deptCount, knowledgeCount int

	db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM providers WHERE tenant_id = $1`, tenantID).Scan(&providerCount)
	db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM departments WHERE tenant_id = $1`, tenantID).Scan(&deptCount)
	db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM knowledge_entries WHERE tenant_id = $1`, tenantID).Scan(&knowledgeCount)

	completionPercentage := 0
	if providerCount > 0 {
		completionPercentage = 33
	}
	if deptCount > 0 {
		completionPercentage = 66
	}
	if knowledgeCount > 0 {
		completionPercentage = 100
	}

	c.JSON(http.StatusOK, gin.H{
		"tenant_id":          tenantID,
		"status":             "completed",
		"providers":          providerCount,
		"departments":        deptCount,
		"knowledge_entries": knowledgeCount,
		"completion":        fmt.Sprintf("%d%%", completionPercentage),
	})
}

// ValidateCSV validates CSV format without processing
func (h *OnboardingHandler) ValidateCSV(c *gin.Context) {
	file, err := c.FormFile("file")
	if err != nil {
		RespondBadRequest(c, "no file provided")
		return
	}

	src, err := file.Open()
	if err != nil {
		RespondInternalError(c, "failed to open file")
		return
	}
	defer src.Close()

	// Read as bytes
	buf := new(bytes.Buffer)
	if _, err := io.Copy(buf, src); err != nil {
		RespondInternalError(c, "failed to read file")
		return
	}

	// Parse CSV
	reader := csv.NewReader(bytes.NewReader(buf.Bytes()))
	records, err := reader.ReadAll()
	if err != nil {
		RespondBadRequest(c, "invalid CSV format: "+err.Error())
		return
	}

	if len(records) < 2 {
		RespondBadRequest(c, "CSV must have header and at least one data row")
		return
	}

	// Validate expected columns
	headers := records[0]
	requiredColumns := map[string]bool{
		"provider_name": false,
		"department": false,
	}

	for _, header := range headers {
		if _, ok := requiredColumns[header]; ok {
			requiredColumns[header] = true
		}
	}

	var missingColumns []string
	for col, found := range requiredColumns {
		if !found {
			missingColumns = append(missingColumns, col)
		}
	}

	if len(missingColumns) > 0 {
		RespondBadRequest(c, "missing required columns: "+fmt.Sprintf("%v", missingColumns))
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"valid":       true,
		"rows":        len(records) - 1,
		"columns":     headers,
	})
}
