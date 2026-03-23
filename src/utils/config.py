"""Configuration management using pydantic-settings."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from dotenv import load_dotenv
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env file if it exists
env_path = Path(__file__).parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)


class AlpacaConfig(BaseSettings):
    """Alpaca API configuration."""
    
    api_key: SecretStr = Field(default="", description="Alpaca API key")
    secret_key: SecretStr = Field(default="", description="Alpaca secret key")
    base_url: str = Field(
        default="https://paper-api.alpaca.markets",
        description="Alpaca API base URL"
    )
    data_url: str = Field(
        default="https://data.alpaca.markets",
        description="Alpaca data API URL"
    )
    paper_trading: bool = Field(default=True, description="Use paper trading")
    rate_limit: int = Field(default=200, description="API rate limit (requests per minute)")
    max_retries: int = Field(default=3, description="Maximum number of API retries")
    
    model_config = SettingsConfigDict(
        env_prefix="ALPACA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    @field_validator("base_url", mode="before")
    @classmethod
    def set_base_url(cls, v: str) -> str:
        """Set base URL based on paper trading mode."""
        # Get paper_trading from environment or default
        paper = os.getenv("ALPACA_PAPER_TRADING", "true").lower() == "true"
        if not v or v == "":
            return (
                "https://paper-api.alpaca.markets" 
                if paper 
                else "https://api.alpaca.markets"
            )
        return v


def parse_comma_separated_list(value: Union[str, List[str]]) -> List[str]:
    """Parse comma-separated string or list into list of strings."""
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        if not value or value.strip() == "":
            return []
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


class TradingConfig(BaseSettings):
    """Trading settings configuration."""
    
    mode: str = Field(default="paper", description="Trading mode: paper or live")
    symbols: List[str] = Field(default_factory=list, description="Default trading symbols")
    timeframes: List[str] = Field(
        default_factory=lambda: ["1Min", "5Min", "1Hour", "1Day"],
        description="Supported timeframes"
    )
    market_open: str = Field(default="09:30", description="Market open time (EST)")
    market_close: str = Field(default="16:00", description="Market close time (EST)")
    
    model_config = SettingsConfigDict(
        env_prefix="TRADING_",
        env_file=".env",
        extra="ignore"
    )
    
    @field_validator("symbols", "timeframes", mode="before")
    @classmethod
    def parse_list_fields(cls, value: Union[str, List[str]]) -> List[str]:
        """Parse comma-separated strings into lists."""
        return parse_comma_separated_list(value)


class RiskConfig(BaseSettings):
    """Risk management configuration."""
    
    max_risk_per_trade: float = Field(
        default=0.02, 
        description="Maximum risk per trade (as decimal)"
    )
    max_position_size: float = Field(
        default=0.10,
        description="Maximum position size (as decimal of portfolio)"
    )
    daily_drawdown_limit: float = Field(
        default=0.05,
        description="Daily drawdown limit (as decimal)"
    )
    max_open_positions: int = Field(
        default=10,
        description="Maximum number of open positions"
    )
    correlation_threshold: float = Field(
        default=0.8,
        description="Correlation threshold for position limits"
    )
    
    model_config = SettingsConfigDict(
        env_prefix="RISK_",
        env_file=".env",
        extra="ignore"
    )
    
    @field_validator("max_risk_per_trade", "max_position_size", "daily_drawdown_limit")
    @classmethod
    def validate_percentage(cls, v: float) -> float:
        """Validate percentage values are between 0 and 1."""
        if not 0 <= v <= 1:
            raise ValueError("Percentage values must be between 0 and 1")
        return v


class DataConfig(BaseSettings):
    """Data ingestion configuration."""
    
    database_path: str = Field(
        default="data/trading.db",
        description="Path to SQLite database"
    )
    cache_ttl_seconds: int = Field(
        default=300,
        description="Cache TTL in seconds"
    )
    cache_max_entries: int = Field(
        default=10000,
        description="Maximum cache entries"
    )
    default_lookback_days: int = Field(
        default=30,
        description="Default lookback period for historical data"
    )
    
    model_config = SettingsConfigDict(
        env_prefix="DATA_",
        env_file=".env",
        extra="ignore"
    )


class LoggingConfig(BaseSettings):
    """Logging configuration."""
    
    level: str = Field(default="INFO", description="Logging level")
    format: str = Field(default="json", description="Log format: json or console")
    app_log_path: str = Field(default="logs/app.log", description="Application log path")
    trades_log_path: str = Field(default="logs/trades.log", description="Trades log path")
    errors_log_path: str = Field(default="logs/errors.log", description="Errors log path")
    rotation_max_bytes: int = Field(
        default=10_485_760,  # 10MB
        description="Log rotation max bytes"
    )
    rotation_backup_count: int = Field(
        default=5,
        description="Log rotation backup count"
    )
    
    model_config = SettingsConfigDict(
        env_prefix="LOG_",
        env_file=".env",
        extra="ignore"
    )


class Settings(BaseSettings):
    """Main application settings."""
    
    alpaca: AlpacaConfig = Field(default_factory=AlpacaConfig)
    trading: TradingConfig = Field(default_factory=TradingConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


def load_yaml_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration from YAML file.
    
    Args:
        config_path: Path to YAML config file. If None, uses default.
        
    Returns:
        Dictionary containing configuration values.
    """
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config" / "settings.yaml"
    else:
        config_path = Path(config_path)
    
    if not config_path.exists():
        return {}
    
    with open(config_path, "r") as f:
        return yaml.safe_load(f) or {}


def merge_settings(yaml_config: Dict[str, Any]) -> Settings:
    """Merge YAML config with environment-based settings.
    
    Args:
        yaml_config: Configuration loaded from YAML file.
        
    Returns:
        Merged Settings object.
    """
    # Start with default settings
    settings = Settings()
    
    # Override with YAML config if present
    if "alpaca" in yaml_config:
        for key, value in yaml_config["alpaca"].items():
            if hasattr(settings.alpaca, key) and not os.getenv(f"ALPACA_{key.upper()}"):
                setattr(settings.alpaca, key, value)
    
    if "trading" in yaml_config:
        for key, value in yaml_config["trading"].items():
            if hasattr(settings.trading, key) and not os.getenv(f"TRADING_{key.upper()}"):
                setattr(settings.trading, key, value)
    
    if "risk" in yaml_config:
        for key, value in yaml_config["risk"].items():
            if hasattr(settings.risk, key) and not os.getenv(f"RISK_{key.upper()}"):
                setattr(settings.risk, key, value)
    
    if "data" in yaml_config:
        for key, value in yaml_config["data"].items():
            if hasattr(settings.data, key) and not os.getenv(f"DATA_{key.upper()}"):
                setattr(settings.data, key, value)
    
    if "logging" in yaml_config:
        for key, value in yaml_config["logging"].items():
            if hasattr(settings.logging, key) and not os.getenv(f"LOG_{key.upper()}"):
                setattr(settings.logging, key, value)
    
    return settings


@lru_cache()
def get_settings(config_path: Optional[str] = None) -> Settings:
    """Get cached settings instance.
    
    Args:
        config_path: Optional path to YAML config file.
        
    Returns:
        Settings instance with merged configuration.
    """
    yaml_config = load_yaml_config(config_path)
    return merge_settings(yaml_config)


def reload_settings(config_path: Optional[str] = None) -> Settings:
    """Reload settings (clears cache).
    
    Args:
        config_path: Optional path to YAML config file.
        
    Returns:
        Fresh Settings instance.
    """
    get_settings.cache_clear()
    return get_settings(config_path)
