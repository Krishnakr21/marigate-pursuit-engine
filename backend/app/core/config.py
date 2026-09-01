from pydantic import field_validator
from pydantic_settings import BaseSettings

# Published in this repository, so they protect nothing. Fine for local development,
# refused in production (see Settings.assert_safe_for_production).
DEV_JWT_SECRET = "marigate_super_secret_jwt_key_32_bytes_min_length_2026"
DEV_SEED_PASSWORD = "password123"

LLM_PROVIDERS = ("auto", "offline", "grok", "groq", "openai")


class Settings(BaseSettings):
    PROJECT_NAME: str = "Marigate Pursuit Engine"
    API_V1_STR: str = "/api/v1"

    # Environment & Security
    ENVIRONMENT: str = "development"
    JWT_SECRET: str = DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Password given to the three starter users the first time the database is created.
    SEED_USER_PASSWORD: str = DEV_SEED_PASSWORD

    # SQLite for local development; production targets Postgres.
    DATABASE_URL: str = "sqlite+aiosqlite:///./marigate_pursuit.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # LLM provider: auto, offline, grok (xAI), groq, openai.
    # "auto" uses whichever API key is set and is offline when there is none.
    LLM_PROVIDER: str = "auto"
    LLM_MODEL: str | None = None  # overrides the provider's default model
    GROK_API_KEY: str | None = None  # xAI key, or a Groq key (gsk_...)
    GROQ_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None

    # Event Bus Strategy
    EVENT_BUS: str = "in_memory"  # in_memory, kafka, rabbitmq

    # External Integration Providers
    EMAIL_PROVIDER: str = "mock"
    CALENDAR_PROVIDER: str = "mock"
    LINKEDIN_PROVIDER: str = "mock"

    # Default Tenant
    DEFAULT_TENANT_ID: str = "tenant_marigate_default"

    # Browser origins allowed to call the API (JSON list in the environment).
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # The backend runs from backend/, so this finds the shared .env in the repository root. A backend/.env wins.
    model_config = {"env_file": ("../.env", ".env"), "case_sensitive": True, "extra": "ignore"}

    @field_validator("LLM_PROVIDER")
    @classmethod
    def _known_llm_provider(cls, value: str) -> str:
        name = (value or "auto").strip().lower()
        if name == "mock":  # the old name for running without a model
            return "offline"
        if name not in LLM_PROVIDERS:
            raise ValueError(f"LLM_PROVIDER '{value}' is not supported. Use one of: {', '.join(LLM_PROVIDERS)}")
        return name

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in ("production", "prod")

    def assert_safe_for_production(self) -> None:
        """Refuse to start a production server on credentials that are public in this repo."""
        if not self.is_production:
            return
        problems = []
        if self.JWT_SECRET == DEV_JWT_SECRET or len(self.JWT_SECRET) < 32:
            problems.append("JWT_SECRET must be your own random value of at least 32 characters")
        if self.SEED_USER_PASSWORD == DEV_SEED_PASSWORD:
            problems.append("SEED_USER_PASSWORD must be changed from the default")
        if problems:
            raise RuntimeError("Refusing to start in production: " + "; ".join(problems))


settings = Settings()
