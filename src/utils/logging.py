"""Structured logging setup using structlog."""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import structlog
from structlog.processors import JSONRenderer

from utils.config import LoggingConfig


def setup_logging(config: Optional[LoggingConfig] = None) -> None:
    """Configure structured logging for the application.
    
    Args:
        config: Logging configuration. If None, uses default.
    """
    if config is None:
        config = LoggingConfig()
    
    # Ensure log directories exist
    log_dir = Path(config.app_log_path).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Configure standard library logging
    log_level = getattr(logging, config.level.upper(), logging.INFO)
    
    # Create formatters
    if config.format == "json":
        formatter = logging.Formatter(
            "%(message)s"  # Structlog handles the formatting
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
    
    # Setup handlers
    handlers: list[logging.Handler] = []
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    handlers.append(console_handler)
    
    # File handlers with rotation
    app_handler = logging.handlers.RotatingFileHandler(
        config.app_log_path,
        maxBytes=config.rotation_max_bytes,
        backupCount=config.rotation_backup_count
    )
    app_handler.setLevel(log_level)
    app_handler.setFormatter(formatter)
    handlers.append(app_handler)
    
    # Error log file
    error_handler = logging.handlers.RotatingFileHandler(
        config.errors_log_path,
        maxBytes=config.rotation_max_bytes,
        backupCount=config.rotation_backup_count
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    handlers.append(error_handler)
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    for handler in handlers:
        root_logger.addHandler(handler)
    
    # Configure structlog
    shared_processors: list[structlog.types.Processor] = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]
    
    if config.format == "json":
        # JSON output
        structlog.configure(
            processors=shared_processors + [JSONRenderer()],
            context_class=dict,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )
    else:
        # Console output
        structlog.configure(
            processors=shared_processors + [
                structlog.dev.ConsoleRenderer(colors=True)
            ],
            context_class=dict,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )


def get_logger(name: Optional[str] = None) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.
    
    Args:
        name: Logger name. If None, uses the calling module name.
        
    Returns:
        Configured structlog logger.
    """
    return structlog.get_logger(name)


class LoggerMixin:
    """Mixin class to add logging capability to any class."""
    
    @property
    def logger(self) -> structlog.stdlib.BoundLogger:
        """Get logger instance for this class."""
        return structlog.get_logger(self.__class__.__name__)


def sanitize_sensitive_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove sensitive information from log data.
    
    Args:
        data: Dictionary that may contain sensitive keys.
        
    Returns:
        Sanitized dictionary with sensitive values masked.
    """
    sensitive_keys = {
        "api_key", "secret_key", "apiKey", "secretKey",
        "password", "token", "access_token", "refresh_token",
        "authorization", "apikey", "secret", "key"
    }
    
    sanitized = {}
    for key, value in data.items():
        key_lower = key.lower()
        if any(s in key_lower for s in sensitive_keys):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_sensitive_data(value)
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_sensitive_data(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value
    
    return sanitized
