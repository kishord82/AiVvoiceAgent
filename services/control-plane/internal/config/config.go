package config

import (
	"fmt"
	"sync"

	"github.com/spf13/viper"
)

var (
	instance *Config
	once     sync.Once
)

type Config struct {
	Server   ServerConfig
	Database DatabaseConfig
	Redis    RedisConfig
	Auth     AuthConfig
	Features FeatureConfig
}

type ServerConfig struct {
	Port            int
	Environment     string
	LogLevel        string
	ShutdownTimeout int
}

type DatabaseConfig struct {
	Host     string
	Port     int
	User     string
	Password string
	DBName   string
	SSLMode  string
	MaxConns int
	MinConns int
}

type RedisConfig struct {
	Host     string
	Port     int
	Password string
	DB       int
	TTL      int
}

type AuthConfig struct {
	KeycloakURL string
	ClientID    string
	ClientSecret string
	JWTSecret   string
	JWTExpiry   int
}

type FeatureConfig struct {
	CSVOnboarding bool
	SupervisorWS  bool
	AuditLog      bool
	PHITracking   bool
}

func Get() *Config {
	once.Do(func() {
		instance = load()
	})
	return instance
}

func load() *Config {
	viper.SetConfigName(".env")
	viper.SetConfigType("env")
	viper.AddConfigPath(".")
	viper.AutomaticEnv()

	// Server defaults
	viper.SetDefault("SERVER_PORT", 8202)
	viper.SetDefault("SERVER_ENVIRONMENT", "development")
	viper.SetDefault("SERVER_LOG_LEVEL", "info")
	viper.SetDefault("SERVER_SHUTDOWN_TIMEOUT", 30)

	// Database defaults
	viper.SetDefault("DB_HOST", "localhost")
	viper.SetDefault("DB_PORT", 5432)
	viper.SetDefault("DB_USER", "vaya")
	viper.SetDefault("DB_PASSWORD", "vaya_dev_2026")
	viper.SetDefault("DB_NAME", "vaya")
	viper.SetDefault("DB_SSLMODE", "disable")
	viper.SetDefault("DB_MAX_CONNS", 25)
	viper.SetDefault("DB_MIN_CONNS", 5)

	// Redis defaults
	viper.SetDefault("REDIS_HOST", "localhost")
	viper.SetDefault("REDIS_PORT", 6379)
	viper.SetDefault("REDIS_PASSWORD", "")
	viper.SetDefault("REDIS_DB", 0)
	viper.SetDefault("REDIS_TTL", 3600)

	// Auth defaults
	viper.SetDefault("KEYCLOAK_URL", "http://localhost:8080")
	viper.SetDefault("AUTH_CLIENT_ID", "vaya-control-plane")
	viper.SetDefault("AUTH_CLIENT_SECRET", "change-me")
	viper.SetDefault("JWT_SECRET", "change-me-in-production")
	viper.SetDefault("JWT_EXPIRY", 3600)

	// Feature flags defaults
	viper.SetDefault("FEATURE_CSV_ONBOARDING", true)
	viper.SetDefault("FEATURE_SUPERVISOR_WS", true)
	viper.SetDefault("FEATURE_AUDIT_LOG", true)
	viper.SetDefault("FEATURE_PHI_TRACKING", true)

	// Try to read config file (optional)
	_ = viper.ReadInConfig()

	cfg := &Config{
		Server: ServerConfig{
			Port:            viper.GetInt("SERVER_PORT"),
			Environment:     viper.GetString("SERVER_ENVIRONMENT"),
			LogLevel:        viper.GetString("SERVER_LOG_LEVEL"),
			ShutdownTimeout: viper.GetInt("SERVER_SHUTDOWN_TIMEOUT"),
		},
		Database: DatabaseConfig{
			Host:     viper.GetString("DB_HOST"),
			Port:     viper.GetInt("DB_PORT"),
			User:     viper.GetString("DB_USER"),
			Password: viper.GetString("DB_PASSWORD"),
			DBName:   viper.GetString("DB_NAME"),
			SSLMode:  viper.GetString("DB_SSLMODE"),
			MaxConns: viper.GetInt("DB_MAX_CONNS"),
			MinConns: viper.GetInt("DB_MIN_CONNS"),
		},
		Redis: RedisConfig{
			Host:     viper.GetString("REDIS_HOST"),
			Port:     viper.GetInt("REDIS_PORT"),
			Password: viper.GetString("REDIS_PASSWORD"),
			DB:       viper.GetInt("REDIS_DB"),
			TTL:      viper.GetInt("REDIS_TTL"),
		},
		Auth: AuthConfig{
			KeycloakURL:  viper.GetString("KEYCLOAK_URL"),
			ClientID:     viper.GetString("AUTH_CLIENT_ID"),
			ClientSecret: viper.GetString("AUTH_CLIENT_SECRET"),
			JWTSecret:    viper.GetString("JWT_SECRET"),
			JWTExpiry:    viper.GetInt("JWT_EXPIRY"),
		},
		Features: FeatureConfig{
			CSVOnboarding: viper.GetBool("FEATURE_CSV_ONBOARDING"),
			SupervisorWS:  viper.GetBool("FEATURE_SUPERVISOR_WS"),
			AuditLog:      viper.GetBool("FEATURE_AUDIT_LOG"),
			PHITracking:   viper.GetBool("FEATURE_PHI_TRACKING"),
		},
	}

	return cfg
}

func (c DatabaseConfig) DSN() string {
	return fmt.Sprintf(
		"postgres://%s:%s@%s:%d/%s?sslmode=%s",
		c.User, c.Password, c.Host, c.Port, c.DBName, c.SSLMode,
	)
}

func (c DatabaseConfig) ConnString() string {
	return fmt.Sprintf(
		"host=%s port=%d user=%s password=%s dbname=%s sslmode=%s",
		c.Host, c.Port, c.User, c.Password, c.DBName, c.SSLMode,
	)
}
