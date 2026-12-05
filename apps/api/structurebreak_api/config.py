from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    app_name: str = "StructureBreak"
    app_version: str = "0.1.0"
    app_base_url: str = "http://localhost:8000"
    public_base_url: str = ""
    log_level: str = "INFO"
    timezone: str = "Europe/Moscow"

    postgres_db: str = "structurebreak"
    postgres_user: str = "structurebreak"
    postgres_password: str = "structurebreak_dev"
    database_url: str = (
        "postgresql+asyncpg://structurebreak:structurebreak_dev@localhost:5432/structurebreak"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20

    valkey_url: str = "redis://localhost:6379/0"
    taskiq_broker_url: str = "redis://localhost:6379/1"

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60
    secrets_encryption_key: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:8000"
    session_cookie_secure: bool = False
    allow_public_registration: bool = True
    max_tenants: int = 3

    binance_testnet: bool = True
    binance_fapi_base_url: str = "https://fapi.binance.com"
    binance_fapi_testnet_url: str = "https://testnet.binancefuture.com"
    binance_ws_base_url: str = "wss://fstream.binance.com"
    market_data_base_url: str = "https://fapi.binance.com"
    binance_api_key: str = ""
    binance_api_secret: str = ""

    llm_primary_base_url: str = "https://opencode.ai/inference/v1"
    llm_primary_api_key: str = ""
    llm_primary_model: str = "deepseek-v4.1-flash"
    llm_primary_timeout_seconds: int = 60
    llm_primary_max_tokens: int = 2000

    embedding_base_url: str = "https://opencode.ai/inference"
    embedding_api_key: str = ""
    embedding_model: str = "qwen3-embedding-8b"
    embedding_dimensions: int = 1024

    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    telegram_admin_id: int = 0
    bot_api_token: str = ""

    vk_group_token: str = ""
    vk_confirmation_token: str = ""
    vk_admin_id: int = 0

    cryptopanic_token: str = ""
    finnhub_api_key: str = ""
    fred_api_key: str = ""
    news_poll_seconds: int = 60
    news_blackout_minutes: int = 30

    risk_default_pct: float = 2.0
    risk_max_pct: float = 5.0
    leverage_default: int = 10
    leverage_max: int = 15
    max_portfolio_heat_pct: float = 10.0
    max_daily_loss_pct: float = 10.0
    max_drawdown_pct: float = 20.0
    max_positions: int = 3
    liquidation_buffer_atr: float = 0.5

    sentry_dsn: str = ""
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.0
    metrics_enabled: bool = True
    metrics_path: str = "/metrics"
    health_path: str = "/health"

    data_dir: Path = Field(default=Path("data"))
    demo_mode: bool = Field(default=True)

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def binance_base_url(self) -> str:
        return self.binance_fapi_testnet_url if self.binance_testnet else self.binance_fapi_base_url

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_primary_api_key and "CHANGE_ME" not in self.llm_primary_api_key)

    @property
    def bot_api_configured(self) -> bool:
        return bool(self.bot_api_token and "CHANGE_ME" not in self.bot_api_token)


@lru_cache
def get_settings() -> Settings:
    return Settings()
