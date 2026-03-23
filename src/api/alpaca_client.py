"""Alpaca API client with async support, retry logic, and rate limiting."""

import asyncio
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Union

from alpaca_trade_api import REST, Stream
from alpaca_trade_api.entity import Account, Clock, Order, Position
from alpaca_trade_api.rest import APIError as AlpacaAPIError

from utils.config import AlpacaConfig, get_settings
from utils.exceptions import APIError, AuthenticationError, RateLimitError
from utils.logging import LoggerMixin, get_logger, sanitize_sensitive_data

logger = get_logger(__name__)


class AlpacaClient(LoggerMixin):
    """Async-capable Alpaca API client with retry logic and error handling."""
    
    def __init__(self, config: Optional[AlpacaConfig] = None):
        """Initialize the Alpaca API client.
        
        Args:
            config: Alpaca configuration. If None, loads from settings.
        """
        self.config = config or get_settings().alpaca
        self._rest_client: Optional[REST] = None
        self._stream_client: Optional[Stream] = None
        self._semaphore = asyncio.Semaphore(5)  # Limit concurrent requests
        
        # Rate limiting
        self._last_request_time: Optional[datetime] = None
        self._min_interval = 1.0 / self.config.rate_limit  # seconds between requests
    
    def _get_rest_client(self) -> REST:
        """Get or create REST API client.
        
        Returns:
            Configured REST client.
        """
        if self._rest_client is None:
            try:
                self._rest_client = REST(
                    key_id=self.config.api_key.get_secret_value(),
                    secret_key=self.config.secret_key.get_secret_value(),
                    base_url=self.config.base_url,
                    raw_data=False
                )
                self.logger.info(
                    "Alpaca REST client initialized",
                    paper_trading=self.config.paper_trading,
                    base_url=self.config.base_url
                )
            except Exception as e:
                self.logger.error("Failed to initialize Alpaca client", error=str(e))
                raise AuthenticationError(f"Failed to initialize Alpaca client: {e}")
        
        return self._rest_client
    
    async def _rate_limited_request(self, func, *args, **kwargs):
        """Execute API request with rate limiting.
        
        Args:
            func: Function to execute.
            *args: Positional arguments.
            **kwargs: Keyword arguments.
            
        Returns:
            Function result.
        """
        async with self._semaphore:
            # Rate limiting delay
            if self._last_request_time is not None:
                elapsed = (datetime.now() - self._last_request_time).total_seconds()
                if elapsed < self._min_interval:
                    delay = self._min_interval - elapsed
                    await asyncio.sleep(delay)
            
            try:
                self._last_request_time = datetime.now()
                
                # Run synchronous API call in thread pool
                result = await asyncio.to_thread(func, *args, **kwargs)
                return result
                
            except AlpacaAPIError as e:
                self._handle_api_error(e)
            except Exception as e:
                self.logger.error("API request failed", error=str(e))
                raise APIError(f"API request failed: {e}")
    
    def _handle_api_error(self, error: AlpacaAPIError) -> None:
        """Handle Alpaca API errors.
        
        Args:
            error: The API error that occurred.
            
        Raises:
            Appropriate exception based on error type.
        """
        # Extract status code from http_error attribute or error object
        # Try multiple locations for the status code
        status_code = None
        http_error = getattr(error, 'http_error', None)
        if http_error:
            status_code = getattr(http_error, 'status', None)
            if status_code is None and hasattr(http_error, 'response'):
                response = getattr(http_error, 'response', None)
                if response:
                    status_code = getattr(response, 'status_code', None)
        # Also check error.code property
        if status_code is None:
            status_code = getattr(error, 'code', None)
        
        message = str(error)
        
        self.logger.error(
            "Alpaca API error",
            status_code=status_code,
            message=message
        )
        
        if status_code == 401 or status_code == 403:
            raise AuthenticationError("Invalid API credentials", status_code=status_code)
        elif status_code == 429:
            raise RateLimitError("Rate limit exceeded", status_code=status_code)
        elif status_code and status_code >= 500:
            raise APIError(f"Alpaca server error: {message}", status_code=status_code)
        else:
            raise APIError(f"API error: {message}", status_code=status_code)
    
    async def _execute_with_retry(self, operation, max_retries: int = 3, backoff_factor: float = 0.5):
        """Execute an operation with exponential backoff retry.
        
        Args:
            operation: Async function to execute.
            max_retries: Maximum number of retry attempts.
            backoff_factor: Backoff multiplier.
            
        Returns:
            Operation result.
            
        Raises:
            Last exception if all retries fail.
        """
        last_exception = None
        
        for attempt in range(max_retries + 1):
            try:
                return await operation()
            except (RateLimitError, APIError) as e:
                last_exception = e
                
                if attempt >= max_retries:
                    break
                
                # Calculate delay with exponential backoff
                delay = backoff_factor * (2 ** attempt)
                self.logger.warning(
                    f"Request failed, retrying in {delay:.1f}s",
                    attempt=attempt + 1,
                    max_retries=max_retries,
                    error=str(e)
                )
                await asyncio.sleep(delay)
        
        raise last_exception
    
    # Account Methods
    
    async def get_account(self) -> Account:
        """Get account information.
        
        Returns:
            Account object with balance and status information.
        """
        self.logger.debug("Fetching account information")
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().get_account()
            )
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    async def get_positions(self) -> List[Position]:
        """Get all open positions.
        
        Returns:
            List of Position objects.
        """
        self.logger.debug("Fetching open positions")
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().list_positions()
            )
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    async def get_position(self, symbol: str) -> Optional[Position]:
        """Get position for a specific symbol.
        
        Args:
            symbol: Stock symbol.
            
        Returns:
            Position object or None if no position exists.
        """
        self.logger.debug("Fetching position", symbol=symbol)
        
        async def _operation():
            try:
                return await self._rate_limited_request(
                    lambda: self._get_rest_client().get_position(symbol)
                )
            except APIError as e:
                # 404 means no position exists
                if e.status_code == 404:
                    return None
                raise
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    async def get_clock(self) -> Clock:
        """Get market clock information.
        
        Returns:
            Clock object with market open/close status.
        """
        self.logger.debug("Fetching market clock")
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().get_clock()
            )
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    # Order Methods
    
    async def submit_order(
        self,
        symbol: str,
        qty: Union[int, float, Decimal],
        side: str,
        order_type: str = "market",
        time_in_force: str = "day",
        limit_price: Optional[Union[float, Decimal]] = None,
        stop_price: Optional[Union[float, Decimal]] = None,
        client_order_id: Optional[str] = None
    ) -> Order:
        """Submit a new order.
        
        Args:
            symbol: Stock symbol.
            qty: Order quantity.
            side: "buy" or "sell".
            order_type: "market", "limit", "stop", or "stop_limit".
            time_in_force: "day", "gtc", "opg", "cls", "ioc", or "fok".
            limit_price: Limit price (required for limit orders).
            stop_price: Stop price (required for stop orders).
            client_order_id: Unique client order ID.
            
        Returns:
            Order object with order details.
        """
        self.logger.info(
            "Submitting order",
            symbol=symbol,
            qty=str(qty),
            side=side,
            order_type=order_type
        )
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().submit_order(
                    symbol=symbol,
                    qty=qty,
                    side=side,
                    type=order_type,
                    time_in_force=time_in_force,
                    limit_price=limit_price,
                    stop_price=stop_price,
                    client_order_id=client_order_id
                )
            )
        
        # Don't retry orders to avoid duplicates
        return await self._execute_with_retry(_operation, max_retries=1)
    
    async def get_orders(
        self,
        status: Optional[str] = None,
        limit: int = 50,
        after: Optional[str] = None,
        until: Optional[str] = None,
        direction: str = "desc"
    ) -> List[Order]:
        """Get list of orders.
        
        Args:
            status: Filter by status ("open", "closed", "all").
            limit: Maximum number of orders to return.
            after: Filter orders after this timestamp.
            until: Filter orders until this timestamp.
            direction: Sort direction ("asc" or "desc").
            
        Returns:
            List of Order objects.
        """
        self.logger.debug("Fetching orders", status=status, limit=limit)
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().list_orders(
                    status=status,
                    limit=limit,
                    after=after,
                    until=until,
                    direction=direction
                )
            )
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    async def get_order(self, order_id: str) -> Order:
        """Get order by ID.
        
        Args:
            order_id: Order ID.
            
        Returns:
            Order object.
        """
        self.logger.debug("Fetching order", order_id=order_id)
        
        async def _operation():
            return await self._rate_limited_request(
                lambda: self._get_rest_client().get_order(order_id)
            )
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    async def cancel_order(self, order_id: str) -> None:
        """Cancel an open order.
        
        Args:
            order_id: Order ID to cancel.
        """
        self.logger.info("Cancelling order", order_id=order_id)
        
        async def _operation():
            await self._rate_limited_request(
                lambda: self._get_rest_client().cancel_order(order_id)
            )
        
        await self._execute_with_retry(_operation, max_retries=1)
    
    async def cancel_all_orders(self) -> None:
        """Cancel all open orders."""
        self.logger.info("Cancelling all orders")
        
        async def _operation():
            await self._rate_limited_request(
                lambda: self._get_rest_client().cancel_all_orders()
            )
        
        await self._execute_with_retry(_operation, max_retries=1)
    
    async def get_bars(
        self,
        symbol: str,
        timeframe: str = "1Day",
        start: Optional[str] = None,
        end: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """Get historical bar data for a symbol.
        
        Args:
            symbol: Stock symbol.
            timeframe: Bar timeframe ("1Min", "5Min", "15Min", "1Hour", "1Day").
            start: Start timestamp (ISO format).
            end: End timestamp (ISO format).
            limit: Maximum number of bars to return.
            
        Returns:
            List of bar dictionaries with OHLCV data.
        """
        self.logger.debug(
            "Fetching bars",
            symbol=symbol,
            timeframe=timeframe,
            start=start,
            end=end
        )
        
        async def _operation():
            client = self._get_rest_client()
            bars = client.get_bars(
                symbol,
                timeframe,
                start=start,
                end=end,
                limit=limit
            )
            # Convert to list of dicts
            return [
                {
                    "timestamp": bar.t,
                    "open": bar.o,
                    "high": bar.h,
                    "low": bar.l,
                    "close": bar.c,
                    "volume": bar.v,
                    "symbol": symbol
                }
                for bar in bars
            ]
        
        return await self._execute_with_retry(_operation, max_retries=self._get_max_retries())
    
    def _get_max_retries(self) -> int:
        """Get max retries from config."""
        return getattr(self.config, 'max_retries', 3)
    
    async def close(self) -> None:
        """Close API client connections."""
        self.logger.info("Closing Alpaca API client")
        self._rest_client = None
        self._stream_client = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
