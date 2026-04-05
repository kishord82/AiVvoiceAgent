package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"syscall"
	"time"

	"github.com/gin-gonic/gin"
	"go.uber.org/zap"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/auth"
	"github.com/vaya-voice/vaya/control-plane/internal/config"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/handlers"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
)

func main() {
	// Load config
	cfg := config.Get()

	// Setup logging
	var logger *zap.Logger
	var err error
	if cfg.Server.Environment == "production" {
		logger, err = zap.NewProduction()
	} else {
		logger, err = zap.NewDevelopment()
	}
	if err != nil {
		log.Fatalf("failed to create logger: %v", err)
	}
	defer logger.Sync()

	// Initialize database
	pool, err := db.GetPool()
	if err != nil {
		logger.Fatal("failed to connect to database", zap.Error(err))
	}
	defer db.Close()

	// Test database connection
	if err := db.Health(context.Background()); err != nil {
		logger.Fatal("database health check failed", zap.Error(err))
	}

	logger.Info("database connected successfully")

	// Setup Gin router
	if cfg.Server.Environment == "production" {
		gin.SetMode(gin.ReleaseMode)
	}

	router := setupRouter(pool, logger)

	// Create HTTP server
	port := strconv.Itoa(cfg.Server.Port)
	srv := &http.Server{
		Addr:         ":" + port,
		Handler:      router,
		ReadTimeout:  15 * time.Second,
		WriteTimeout: 15 * time.Second,
		IdleTimeout:  60 * time.Second,
	}

	// Start server in goroutine
	go func() {
		logger.Info(fmt.Sprintf("Vaya Control Plane starting on port %s", port))
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			logger.Fatal("failed to start server", zap.Error(err))
		}
	}()

	// Wait for shutdown signal
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	logger.Info("shutting down server...")
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(cfg.Server.ShutdownTimeout)*time.Second)
	defer cancel()

	if err := srv.Shutdown(ctx); err != nil {
		logger.Fatal("server forced to shutdown", zap.Error(err))
	}

	logger.Info("server exited gracefully")
}

func setupRouter(pool *pgxpool.Pool, logger *zap.Logger) *gin.Engine {
	router := gin.New()

	// Global middleware
	router.Use(middleware.CorrelationMiddleware())
	router.Use(middleware.LoggingMiddleware(logger))
	router.Use(gin.Recovery())

	// Health check (no auth required)
	router.GET("/health", func(c *gin.Context) {
		if err := db.Health(c.Request.Context()); err != nil {
			c.JSON(http.StatusServiceUnavailable, gin.H{
				"status": "unhealthy",
				"error":  err.Error(),
			})
			return
		}
		c.JSON(http.StatusOK, gin.H{
			"status":  "healthy",
			"service": "vaya-control-plane",
			"version": "1.0.0",
		})
	})

	// Initialize handlers
	tenantHandler := handlers.NewTenantHandler(pool)
	knowledgeHandler := handlers.NewKnowledgeHandler(pool)
	providerHandler := handlers.NewProviderHandler(pool)
	departmentHandler := handlers.NewDepartmentHandler(pool)
	personaHandler := handlers.NewPersonaHandler(pool)
	sessionHandler := handlers.NewSessionHandler(pool)
	usageHandler := handlers.NewUsageHandler(pool)
	auditHandler := handlers.NewAuditHandler(pool)
	featureHandler := handlers.NewFeatureHandler(pool)
	onboardingHandler := handlers.NewOnboardingHandler(pool)
	supervisorWSHandler := handlers.NewSupervisorWSHandler(pool)

	// Rate limiter
	rateLimiter := middleware.NewRateLimiter(100)

	// API v1 group with auth middleware
	v1 := router.Group("/api/v1")
	v1.Use(auth.AuthMiddleware())
	v1.Use(middleware.TenantMiddleware(pool))
	v1.Use(rateLimiter.RateLimitMiddleware())
	{
		// Tenants (admin endpoints)
		v1.GET("/tenants", auth.RequireRole("admin"), tenantHandler.ListTenants)
		v1.POST("/tenants", auth.RequireRole("admin"), tenantHandler.CreateTenant)
		v1.GET("/tenants/:id", tenantHandler.GetTenant)
		v1.PUT("/tenants/:id", tenantHandler.UpdateTenant)
		v1.DELETE("/tenants/:id", auth.RequireRole("admin"), tenantHandler.DeleteTenant)

		// Knowledge Base
		v1.GET("/knowledge", knowledgeHandler.ListKnowledge)
		v1.POST("/knowledge", knowledgeHandler.CreateKnowledge)
		v1.GET("/knowledge/search", knowledgeHandler.SearchKnowledge)
		v1.PUT("/knowledge/:id", knowledgeHandler.UpdateKnowledge)
		v1.DELETE("/knowledge/:id", knowledgeHandler.DeleteKnowledge)

		// Providers
		v1.GET("/providers", providerHandler.ListProviders)
		v1.POST("/providers", providerHandler.CreateProvider)
		v1.GET("/providers/search", providerHandler.SearchProviders)
		v1.GET("/providers/:pid", providerHandler.GetProvider)
		v1.PUT("/providers/:pid", providerHandler.UpdateProvider)

		// Departments
		v1.GET("/departments", departmentHandler.ListDepartments)
		v1.POST("/departments", departmentHandler.CreateDepartment)
		v1.GET("/departments/:id", departmentHandler.GetDepartment)
		v1.PUT("/departments/:id", departmentHandler.UpdateDepartment)

		// Voice Personas
		v1.GET("/personas", personaHandler.ListPersonas)
		v1.POST("/personas", personaHandler.CreatePersona)
		v1.GET("/personas/:id", personaHandler.GetPersona)
		v1.PUT("/personas/:id", personaHandler.UpdatePersona)

		// Call Sessions
		v1.GET("/sessions", sessionHandler.ListSessions)
		v1.GET("/sessions/:sid", sessionHandler.GetSession)
		v1.GET("/sessions/:sid/transcript", sessionHandler.GetTranscript)
		v1.POST("/sessions/:sid/supervisor-action", auth.RequireRole("supervisor"), sessionHandler.AddSupervisorAction)

		// Usage & Metering
		v1.GET("/usage", usageHandler.GetUsage)
		v1.GET("/usage/daily", usageHandler.GetDailyUsage)
		v1.POST("/usage/record", usageHandler.RecordUsage)

		// CSV Onboarding
		v1.POST("/onboard/csv", onboardingHandler.UploadCSV)
		v1.GET("/onboard/status", onboardingHandler.GetOnboardStatus)
		v1.POST("/onboard/validate-csv", onboardingHandler.ValidateCSV)

		// Feature Flags
		v1.GET("/features", featureHandler.ListFeatureFlags)
		v1.GET("/features/:name", featureHandler.GetFeatureFlag)
		v1.PUT("/features/:name", auth.RequireRole("admin"), featureHandler.UpdateFeatureFlag)
		v1.PUT("/features/:name/tenant", auth.RequireRole("admin"), featureHandler.UpdateTenantFeatureFlag)
		v1.GET("/features/check", featureHandler.CheckFeatureFlag)

		// Audit & Compliance
		v1.GET("/audit", auditHandler.GetAuditLog)
		v1.GET("/audit/phi", auditHandler.GetPHIAccessLog)
		v1.POST("/audit/log", auditHandler.LogAuditEntry)
		v1.POST("/audit/phi", auditHandler.LogPHIAccess)

		// Supervisor WebSocket
		v1.GET("/ws/supervisor", supervisorWSHandler.HandleSupervisorWebSocket)
	}

	return router
}
