"""Application settings.

Every business number from BRIEF.md lives here and is read from the environment,
so it can change without code edits. See `.env.example` for the full list.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    APP_NAME: str = "Surplus Food"
    ENV: str = "dev"
    API_V1_PREFIX: str = "/api/v1"

    # --- Database ---
    # Async driver for the app; Alembic (sync) derives its own URL in later milestones.
    DATABASE_URL: str = "postgresql+asyncpg://app:app@db:5432/app"

    # --- Time ---
    # Timestamps are stored in UTC; all business rules use this zone.
    TIMEZONE: str = "Europe/Sarajevo"

    # --- Phone / OTP login (BRIEF rules 18, 19) ---
    PHONE_PREFIXES: str = "+387"
    OTP_LENGTH: int = 6
    OTP_TTL_MINUTES: int = 5
    OTP_MAX_ATTEMPTS: int = 5
    OTP_MAX_PER_PHONE_PER_HOUR: int = 3
    OTP_MAX_PER_IP_PER_HOUR: int = 10

    # --- Reservations (BRIEF rules 4-10) ---
    RESERVE_CUTOFF_MINUTES_BEFORE_END: int = 15
    CANCEL_CUTOFF_MINUTES_BEFORE_START: int = 60
    MAX_OPEN_RESERVATIONS: int = 2
    MAX_BAGS_PER_RESERVATION: int = 2
    RESERVE_MAX_PER_USER_PER_HOUR: int = 20

    # --- No-shows and blocks (BRIEF rules 15, 16) ---
    NO_SHOW_GRACE_MINUTES: int = 15
    NO_SHOW_JOB_INTERVAL_MINUTES: int = 10
    NO_SHOW_BLOCK_THRESHOLD: int = 2
    NO_SHOW_WINDOW_DAYS: int = 30
    BLOCK_DAYS: int = 30

    # --- Fees (BRIEF section 1, partners table) ---
    DEFAULT_FEE_PER_BAG: int = 100  # feninga (1 KM)
    DEFAULT_FREE_PERIOD_DAYS: int = 90

    # --- Daily offer creation job (BRIEF rule 2) ---
    DAILY_OFFER_HOUR_LOCAL: int = 5

    # --- Ratings (BRIEF rule 20) ---
    RATING_WINDOW_DAYS: int = 7

    # --- Auth tokens (BRIEF section 7) ---
    ACCESS_TOKEN_TTL_MINUTES: int = 15
    REFRESH_TOKEN_TTL_DAYS: int = 30
    JWT_SECRET: str = "change-me-in-prod"
    COOKIE_SECURE: bool = False  # True behind HTTPS in production
    LOGIN_MAX_FAILED_PER_EMAIL_PER_HOUR: int = 10

    # --- SMS (BRIEF section 7) ---
    # "console" prints messages (dev/tests); "http" uses a configured provider (not chosen yet).
    SMS_PROVIDER: str = "console"
    SMS_HTTP_URL: str = ""
    SMS_HTTP_API_KEY: str = ""

    @property
    def phone_prefix_list(self) -> list[str]:
        return [p.strip() for p in self.PHONE_PREFIXES.split(",") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
