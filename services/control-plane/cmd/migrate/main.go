package main

import (
	"flag"
	"fmt"
	"log"

	"github.com/golang-migrate/migrate/v4"
	_ "github.com/golang-migrate/migrate/v4/database/postgres"
	_ "github.com/golang-migrate/migrate/v4/source/file"
	"github.com/vaya-voice/vaya/control-plane/internal/config"
)

func main() {
	command := flag.String("cmd", "up", "migration command: up, down, version, force")
	flag.Parse()

	cfg := config.Get()
	dbURL := cfg.Database.DSN()

	m, err := migrate.New(
		"file://migrations",
		dbURL,
	)
	if err != nil {
		log.Fatalf("failed to create migration instance: %v", err)
	}
	defer m.Close()

	switch *command {
	case "up":
		if err := m.Up(); err != nil && err != migrate.ErrNoChange {
			log.Fatalf("migration up failed: %v", err)
		}
		log.Println("migrations applied successfully")

	case "down":
		if err := m.Down(); err != nil && err != migrate.ErrNoChange {
			log.Fatalf("migration down failed: %v", err)
		}
		log.Println("migrations rolled back successfully")

	case "version":
		version, dirty, err := m.Version()
		if err != nil {
			log.Fatalf("failed to get version: %v", err)
		}
		log.Printf("version: %d, dirty: %v", version, dirty)

	case "force":
		if flag.NArg() == 0 {
			log.Fatal("force command requires version argument")
		}
		version := flag.Args()[0]
		v := 0
		if _, err := fmt.Sscanf(version, "%d", &v); err != nil {
			log.Fatalf("invalid version: %v", err)
		}
		if err := m.Force(v); err != nil {
			log.Fatalf("force failed: %v", err)
		}
		log.Printf("forced to version %d", v)

	default:
		log.Fatalf("unknown command: %s", *command)
	}
}
