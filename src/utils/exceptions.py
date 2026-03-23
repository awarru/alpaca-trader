"""Custom exceptions for the trading system."""


class TradingError(Exception):
    """Base exception for all trading-related errors."""
    pass


class ConfigurationError(TradingError):
    """Raised when there's a configuration error."""
    pass


class APIError(TradingError):
    """Base exception for API-related errors."""
    
    def __init__(self, message: str, status_code: int = None, response: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response or {}


class AuthenticationError(APIError):
    """Raised when API authentication fails."""
    pass


class RateLimitError(APIError):
    """Raised when API rate limit is exceeded."""
    pass


class OrderError(TradingError):
    """Raised when there's an error with order submission or management."""
    pass


class RiskLimitExceededError(TradingError):
    """Raised when a risk limit is exceeded."""
    
    def __init__(self, message: str, risk_type: str = ""):
        super().__init__(message)
        self.risk_type = risk_type


class DataError(TradingError):
    """Raised when there's a data-related error."""
    pass


class ValidationError(TradingError):
    """Raised when data validation fails."""
    pass


class ExecutionError(TradingError):
    """Raised when order execution fails."""
    
    def __init__(self, message: str, order_id: str = ""):
        super().__init__(message)
        self.order_id = order_id
