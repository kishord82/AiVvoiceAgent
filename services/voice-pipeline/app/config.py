"""Vaya Voice Pipeline — Configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Voice pipeline settings loaded from environment."""

    # Server
    host: str = "0.0.0.0"
    port: int = 8100
    debug: bool = False

    # Database
    database_url: str = "postgres://vaya:vaya_dev_2026@localhost:5432/vaya"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_cache_ttl: int = 300

    # STT Providers
    deepgram_api_key: str = ""
    sarvam_api_key: str = ""

    # TTS Providers
    cartesia_api_key: str = ""
    azure_tts_key: str = ""
    azure_tts_region: str = "centralindia"
    sarvam_tts_api_key: str = ""

    # LLM Providers
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = "gpt-4o-mini"
    anthropic_api_key: str = ""

    # Telephony
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    exotel_api_key: str = ""
    exotel_api_token: str = ""

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "vaya_minio"
    minio_secret_key: str = "vaya_minio_2026"
    minio_bucket_recordings: str = "vaya-recordings"
    minio_use_ssl: bool = False

    # NATS
    nats_url: str = "nats://localhost:4222"

    # Observability
    otel_endpoint: str = "http://localhost:4317"
    log_level: str = "debug"

    # Voice Pipeline
    vad_silence_threshold_ms: int = 600
    barge_in_min_duration_ms: int = 500
    filler_delay_threshold_ms: int = 500
    max_response_tokens: int = 150
    latency_target_p50_ms: int = 800
    latency_target_p95_ms: int = 1200

    # Feature Flags
    feature_outbound_enabled: bool = False
    feature_sentiment_enabled: bool = True
    feature_acoustic_classifier_enabled: bool = False

    model_config = {"env_prefix": "", "env_file": ".env", "extra": "ignore"}


settings = Settings()
