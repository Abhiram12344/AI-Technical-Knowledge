import logging
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("app.config")

DEFAULT_DEV_SECRET_KEY = "dev-secret-key-change-this-in-production-knowledge-ai-2026-super-secure"


class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Technical Knowledge Assistant"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    ENVIRONMENT: str = "development"  # development | staging | production

    # Security & JWT
    SECRET_KEY: str = DEFAULT_DEV_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    SESSION_REFRESH_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_MINUTES: int = 15
    JWT_ISSUER: str = "technical-km-api"
    BCRYPT_ROUNDS: int = 12
    ENFORCE_STRONG_PASSWORDS: bool = True

    # Optional SMTP Configuration (for real password-reset emails in production)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    # Database (SQLite locally, PostgreSQL in production)
    DATABASE_URL: str = "sqlite:///./data/app.db"
    DB_POOL_SIZE: int = 15
    DB_MAX_OVERFLOW: int = 30
    DB_POOL_TIMEOUT_SECONDS: int = 30
    DB_POOL_RECYCLE_SECONDS: int = 1800

    # Traffic Protection & Scalability
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 180
    RATE_LIMIT_AUTH_PER_MINUTE: int = 30
    RATE_LIMIT_CHAT_PER_MINUTE: int = 30
    MAX_CONCURRENT_REQUESTS: int = 100
    PROVIDER_HEALTH_CACHE_TTL_SECONDS: int = 30
    EMBEDDING_CACHE_MAX_SIZE: int = 512
    VECTOR_STORE_CACHE_MAX_USERS: int = 64
    WEB_CONCURRENCY: int = 2
    ENABLE_METRICS_ENDPOINT: bool = True

    # LLM Provider Selection ('ollama' or 'gemini')
    LLM_PROVIDER: str = "ollama"

    # Ollama Local LLM (single URL or comma-separated weighted pool: url1|2,url2|1)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_BASE_URLS: str = ""
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_TIMEOUT_SECONDS: int = 60

    # Google Gemini Cloud LLM (single key or comma-separated pool: key1,key2,key3)
    GEMINI_API_KEY: str = ""
    GEMINI_API_KEYS: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_TIMEOUT_SECONDS: int = 30

    # AI Traffic Load Balancing & Fair Scheduling
    LLM_LB_STRATEGY: str = "round_robin"  # round_robin | weighted_round_robin | least_connections | adaptive
    LLM_CIRCUIT_FAILURE_THRESHOLD: int = 3
    LLM_CIRCUIT_COOLDOWN_SECONDS: int = 30
    LLM_MAX_CONCURRENT_REQUESTS: int = 16
    LLM_QUEUE_MAX_SIZE: int = 200
    LLM_QUEUE_TIMEOUT_SECONDS: int = 30

    # CORS & Deployment
    FRONTEND_URL: str = "http://localhost:5173"
    ALLOWED_ORIGINS: str = ""

    # Embeddings ('auto' uses lightweight 384-dim vectors on Render 512MB free tier to prevent OOM)
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BACKEND: str = "auto"  # auto | local | lightweight
    EMBEDDING_BATCH_SIZE: int = 16

    # RAG Configuration
    DEFAULT_TOP_K: int = 5
    DEFAULT_SIMILARITY_THRESHOLD: float = 0.35
    DEFAULT_CHUNK_SIZE: int = 800
    DEFAULT_CHUNK_OVERLAP: int = 100
    MAX_UPLOAD_SIZE_MB: int = 50

    # Storage Paths
    DATA_DIR: str = "./data"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            trimmed = value.strip()
            # Guard against accidental copy-paste of 'DATABASE_URL=' prefix or surrounding quotes
            if trimmed.startswith("DATABASE_URL="):
                trimmed = trimmed[len("DATABASE_URL="):].strip()
            if (trimmed.startswith('"') and trimmed.endswith('"')) or (
                trimmed.startswith("'") and trimmed.endswith("'")
            ):
                trimmed = trimmed[1:-1].strip()
            # Render, Heroku, and some Postgres providers emit postgres:// which SQLAlchemy 2.0 rejects
            if trimmed.startswith("postgres://"):
                trimmed = "postgresql://" + trimmed[len("postgres://"):]
            # Strip channel_binding query param which causes psycopg2-binary OperationalError on Neon URLs
            if trimmed.startswith("postgresql") and "channel_binding=" in trimmed:
                parts = urlsplit(trimmed)
                filtered_qs = [
                    (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                    if k.lower() != "channel_binding"
                ]
                trimmed = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(filtered_qs), parts.fragment))
            return trimmed
        return value

    @field_validator("ENVIRONMENT", mode="before")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().lower()
        return "development"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT in {"production", "prod"}

    @property
    def smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_FROM_EMAIL)

    @property
    def data_path(self) -> Path:
        p = Path(self.DATA_DIR).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def user_docs_path(self, user_id: int) -> Path:
        p = self.data_path / "users" / str(user_id) / "documents"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def user_vector_path(self, user_id: int) -> Path:
        p = self.data_path / "users" / str(user_id) / "vector_store"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def validate_production_settings(self) -> None:
        """Fail fast or warn on insecure configuration when running in production."""
        if self.is_production:
            if not self.SECRET_KEY or self.SECRET_KEY == DEFAULT_DEV_SECRET_KEY or len(self.SECRET_KEY) < 32:
                raise RuntimeError(
                    "Insecure SECRET_KEY detected in production! "
                    "Set a strong random SECRET_KEY (>= 32 characters) in environment variables."
                )
            if self.DATABASE_URL.startswith("sqlite"):
                logger.warning(
                    "Running in production with SQLite. Ephemeral cloud disks lose SQLite data on redeploy; "
                    "set DATABASE_URL to a managed PostgreSQL instance for persistent storage."
                )
            if self.LLM_PROVIDER.lower() == "ollama" and not self.GEMINI_API_KEY:
                logger.warning(
                    "LLM_PROVIDER is 'ollama' in production and GEMINI_API_KEY is empty. "
                    "Cloud deployments typically use LLM_PROVIDER=gemini."
                )

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
# Ensure data root directory is prepared
_ = settings.data_path
