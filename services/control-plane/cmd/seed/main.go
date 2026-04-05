package main

import (
	"context"
	"log"

	"github.com/google/uuid"
	"github.com/vaya-voice/vaya/control-plane/internal/config"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
)

func main() {
	cfg := config.Get()

	// Get database pool
	pool, err := db.GetPool()
	if err != nil {
		log.Fatalf("failed to connect to database: %v", err)
	}
	defer db.Close()

	ctx := context.Background()

	// Seed test tenants
	hospital := uuid.New().String()
	hotel := uuid.New().String()

	log.Println("seeding test tenants...")

	_, err = pool.Exec(ctx, `
		INSERT INTO tenants (id, name, type, subscription_tier, status, created_at, updated_at)
		VALUES
			($1, 'City Medical Center', 'hospital', 'professional', 'active', NOW(), NOW()),
			($2, 'Grand Plaza Hotel', 'hotel', 'professional', 'active', NOW(), NOW())
		ON CONFLICT (id) DO NOTHING
	`, hospital, hotel)
	if err != nil {
		log.Fatalf("failed to seed tenants: %v", err)
	}

	// Seed providers for hospital
	log.Println("seeding providers...")
	doctors := []struct {
		name, title string
	}{
		{"Dr. Sarah Johnson", "Emergency Physician"},
		{"Dr. Michael Chen", "Cardiologist"},
		{"Dr. Emily Rodriguez", "Pediatrician"},
		{"Dr. James Wilson", "Neurologist"},
		{"Dr. Lisa Anderson", "Surgeon"},
	}

	for _, doc := range doctors {
		_, err := pool.Exec(ctx, `
			INSERT INTO providers (id, tenant_id, name, title, department, phone, email, status, created_at, updated_at)
			VALUES ($1, $2, $3, $4, $5, $6, $7, 'active', NOW(), NOW())
			ON CONFLICT (tenant_id, name) DO NOTHING
		`,
			uuid.New().String(), hospital, doc.name, doc.title, "General", "+1-555-0100", doc.name+"@medical.local", "active")
		if err != nil {
			log.Printf("failed to seed provider %s: %v", doc.name, err)
		}
	}

	// Seed departments
	log.Println("seeding departments...")
	departments := []string{"Emergency", "Cardiology", "Pediatrics", "Neurology", "Surgery"}

	for _, dept := range departments {
		_, err := pool.Exec(ctx, `
			INSERT INTO departments (id, tenant_id, name, status, created_at, updated_at)
			VALUES ($1, $2, $3, 'active', NOW(), NOW())
			ON CONFLICT (tenant_id, name) DO NOTHING
		`,
			uuid.New().String(), hospital, dept)
		if err != nil {
			log.Printf("failed to seed department %s: %v", dept, err)
		}
	}

	// Seed knowledge base entries
	log.Println("seeding knowledge base...")
	knowledge := []struct {
		category, intent, question, answer string
	}{
		{"Medical", "appointment_scheduling", "How do I schedule a doctor's appointment?", "Call our scheduling line or use our online portal"},
		{"Medical", "insurance_info", "What insurance plans do you accept?", "We accept all major insurance providers"},
		{"Medical", "emergency_procedure", "What is an emergency procedure?", "An emergency procedure is a medical operation required immediately due to urgent health conditions"},
		{"Medical", "admission_process", "How long is the admission process?", "Admission typically takes 30-45 minutes for regular cases"},
		{"Medical", "visiting_hours", "What are the visiting hours?", "Visiting hours are 9 AM to 8 PM daily"},
		{"Medical", "medication_refill", "Can you refill my prescription?", "Yes, contact your doctor's office or use our pharmacy refill service"},
		{"Medical", "test_results", "When will I get my test results?", "Most results are available within 24-48 hours"},
		{"Medical", "patient_rights", "What are my patient rights?", "Patients have the right to privacy, informed consent, and quality care"},
		{"Medical", "billing_inquiry", "How do I check my bill?", "View your bill through our patient portal or call our billing department"},
		{"Medical", "discharge_instructions", "What are discharge instructions?", "Instructions provided upon leaving hospital covering care, medications, and follow-ups"},
	}

	for _, k := range knowledge {
		_, err := pool.Exec(ctx, `
			INSERT INTO knowledge_entries (id, tenant_id, category, intent, question, answer, confidence, created_at, updated_at)
			VALUES ($1, $2, $3, $4, $5, $6, 0.95, NOW(), NOW())
			ON CONFLICT (tenant_id, intent) DO NOTHING
		`,
			uuid.New().String(), hospital, k.category, k.intent, k.question, k.answer)
		if err != nil {
			log.Printf("failed to seed knowledge entry %s: %v", k.intent, err)
		}
	}

	// Seed feature flags
	log.Println("seeding feature flags...")
	flags := []struct {
		name, description string
		enabled           bool
	}{
		{"CSV_ONBOARDING", "Enable CSV bulk upload for providers and knowledge", true},
		{"SUPERVISOR_WS", "Enable real-time supervisor WebSocket feed", true},
		{"AUDIT_LOG", "Enable audit logging for compliance", true},
		{"PHI_TRACKING", "Enable PHI access tracking for HIPAA", true},
		{"SENTIMENT_ANALYSIS", "Enable call sentiment analysis", true},
		{"PROVIDER_MAPPING", "Enable intelligent provider mapping", false},
	}

	for _, flag := range flags {
		_, err := pool.Exec(ctx, `
			INSERT INTO feature_flags (id, name, description, enabled, global_enabled, tenant_id, created_at, updated_at)
			VALUES ($1, $2, $3, $4, $5, NULL, NOW(), NOW())
			ON CONFLICT (name, tenant_id) DO NOTHING
		`,
			uuid.New().String(), flag.name, flag.description, flag.enabled, flag.enabled)
		if err != nil {
			log.Printf("failed to seed feature flag %s: %v", flag.name, err)
		}
	}

	log.Println("seeding completed successfully!")
	log.Printf("Hospital tenant ID: %s", hospital)
	log.Printf("Hotel tenant ID: %s", hotel)
}
