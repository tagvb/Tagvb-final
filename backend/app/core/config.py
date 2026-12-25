from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "TAG-VB API"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = Field(..., description="PostgreSQL (Supabase) or SQLAlchemy DB URI")
    DB_SSL_REQUIRE: bool = True

    JWT_SECRET_KEY: str = Field(..., min_length=16, description="Secret key for signing JWTs")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    CORS_ORIGINS: str = "http://localhost:5173"

    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: str | None = None
    ADMIN_FULL_NAME: str = "TAG-VB System Admin"
    ADMIN_PHONE: str | None = None

    # Supabase Storage configuration
    SUPABASE_URL: str | None = None
    SUPABASE_SERVICE_ROLE_KEY: str | None = None
    SUPABASE_PORTFOLIO_BUCKET: str = "tagvb-portfolio-images"
    SUPABASE_DOCS_BUCKET: str = "tagvb-verification-docs"
    STORAGE_BACKEND: str = "auto"  # "auto" | "supabase" | "local"
    MAX_IMAGE_UPLOAD_MB: int = 10
    MAX_DOC_UPLOAD_MB: int = 10
    SIGNED_URL_EXPIRES_SECONDS: int = 900

    # Second Supabase Project — Dedicated Blockchain Audit Ledger
    LEDGER_SUPABASE_URL: str | None = None
    LEDGER_SUPABASE_SERVICE_ROLE_KEY: str | None = None
    LEDGER_POW_DIFFICULTY: str = "00"
    LEDGER_MAX_NONCE: int = 5_000_000
    LEDGER_MAX_CONCURRENCY_RETRIES: int = 5
    LEDGER_REQUEST_TIMEOUT_SECONDS: float = 10.0

    # Part 8 — Trust Score Engine Configuration (weights must sum to 1.0)
    MIN_TRUST_THRESHOLD: float = 0.60
    TRUST_W_VERIFICATION: float = 0.25
    TRUST_W_PERFORMANCE: float = 0.15
    TRUST_W_QUALITY: float = 0.20
    TRUST_W_REPUTATION: float = 0.15
    TRUST_W_RELIABILITY: float = 0.15
    TRUST_W_PAST_EVENTS: float = 0.10

    # Part 9 — Genetic Algorithm Configuration (fitness weights must sum to 1.0)
    GA_POPULATION_SIZE: int = 50
    GA_GENERATIONS: int = 100
    GA_CROSSOVER_PROB: float = 0.8
    GA_MUTATION_PROB: float = 0.1
    GA_ELITISM_COUNT: int = 4
    GA_TOP_K_BUNDLES: int = 5
    GA_W_TRUST: float = 0.25
    GA_W_QUALITY: float = 0.20
    GA_W_COMPATIBILITY: float = 0.25
    GA_W_COST: float = 0.15
    GA_W_RISK: float = 0.15

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize postgres:// or postgresql:// URIs to use the psycopg v3 driver."""
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origins_list(self) -> List[str]:
        configured = [
            origin.strip().rstrip("/")
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]
        production_origin = "https://tagvb-final.vercel.app"
        if self.APP_ENV.strip().lower() == "production":
            origins = [
                origin
                for origin in configured
                if not origin.startswith("http://localhost")
                and not origin.startswith("http://127.0.0.1")
            ]
            if production_origin not in origins:
                origins.append(production_origin)
            return origins

        local_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
        return list(dict.fromkeys([*configured, *local_origins, production_origin]))

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
