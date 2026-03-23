"""Execution engine for processing signals and placing orders."""

from typing import Dict, List, Optional

from api.alpaca_client import AlpacaClient
from portfolio.manager import PortfolioManager
from strategies.base import Signal, SignalAction
from utils.config import Settings
from utils.logging import get_logger
from utils.exceptions import ExecutionError, RiskLimitExceededError

logger = get_logger(__name__)


class ExecutionEngine:
    """Executes trading signals by placing orders with the broker.
    
    Responsibilities:
    - Convert signals to orders
    - Validate orders against risk limits
    - Submit orders to Alpaca
    - Track order status
    - Update portfolio on fills
    """
    
    def __init__(self, 
                 alpaca_client: AlpacaClient,
                 portfolio: PortfolioManager,
                 settings: Settings):
        """Initialize execution engine.
        
        Args:
            alpaca_client: Alpaca API client
            portfolio: Portfolio manager
            settings: Application settings
        """
        self.client = alpaca_client
        self.portfolio = portfolio
        self.settings = settings
        self.risk_config = settings.risk
        
        logger.info("execution_engine_initialized")
    
    async def execute_signals(self, signals: List[Signal]) -> List[Dict]:
        """Execute a batch of trading signals.
        
        Args:
            signals: List of Signal objects to execute
            
        Returns:
            List of order results
        """
        results = []
        
        for signal in signals:
            try:
                result = await self.execute_signal(signal)
                results.append(result)
            except Exception as e:
                logger.error(
                    "signal_execution_failed",
                    symbol=signal.symbol,
                    error=str(e)
                )
                results.append({
                    "success": False,
                    "symbol": signal.symbol,
                    "error": str(e)
                })
        
        return results
    
    async def execute_signal(self, signal: Signal) -> Dict:
        """Execute a single trading signal.
        
        Args:
            signal: Signal to execute
            
        Returns:
            Order result dictionary
            
        Raises:
            RiskLimitExceededError: If signal violates risk limits
            ExecutionError: If order submission fails
        """
        symbol = signal.symbol
        action = signal.action
        quantity = signal.quantity
        
        logger.info(
            "processing_signal",
            symbol=symbol,
            action=action.value,
            quantity=quantity
        )
        
        # Validate signal
        if not self._validate_signal(signal):
            raise RiskLimitExceededError(
                f"Signal for {symbol} violates risk limits",
                risk_type="VALIDATION"
            )
        
        # Calculate order side
        side = "buy" if action == SignalAction.BUY else "sell"
        
        # Check portfolio constraints
        if side == "buy":
            if self.portfolio.has_position(symbol):
                logger.warning("position_already_exists", symbol=symbol)
                raise RiskLimitExceededError(
                    f"Cannot buy {symbol}: already have a position",
                    risk_type="DUPLICATE_POSITION"
                )
            if not self._can_buy(symbol, quantity):
                raise RiskLimitExceededError(
                    f"Cannot buy {symbol}: insufficient funds or position limit",
                    risk_type="BUYING_POWER"
                )
        elif side == "sell":
            if not self._can_sell(symbol, quantity):
                raise RiskLimitExceededError(
                    f"Cannot sell {symbol}: insufficient position",
                    risk_type="POSITION"
                )
        
        # Submit order
        try:
            order = await self.client.submit_order(
                symbol=symbol,
                qty=quantity,
                side=side,
                order_type="market",
                time_in_force="day"
            )
            
            logger.info(
                "order_submitted",
                symbol=symbol,
                order_id=order.id,
                side=side,
                qty=quantity
            )
            
            return {
                "success": True,
                "symbol": symbol,
                "order_id": order.id,
                "side": side,
                "qty": quantity,
                "status": order.status
            }
            
        except Exception as e:
            logger.error(
                "order_submission_failed",
                symbol=symbol,
                error=str(e)
            )
            raise ExecutionError(
                f"Failed to submit order for {symbol}: {e}",
                order_id=""
            )
    
    def _validate_signal(self, signal: Signal) -> bool:
        """Validate signal against basic constraints."""
        if signal.quantity <= 0:
            logger.warning("invalid_quantity", quantity=signal.quantity)
            return False
        
        if signal.confidence < 0.5:
            logger.warning("low_confidence_signal", confidence=signal.confidence)
        
        return True
    
    def _can_buy(self, symbol: str, quantity: float) -> bool:
        """Check if buy order is allowed."""
        current_positions = len(self.portfolio.get_all_positions())
        if not self.portfolio.has_position(symbol) and current_positions >= self.risk_config.max_open_positions:
            logger.warning(
                "max_positions_reached",
                current=current_positions,
                max=self.risk_config.max_open_positions
            )
            return False
        
        if self.portfolio.get_buying_power() <= 0:
            logger.warning("no_buying_power")
            return False
        
        return True
    
    def _can_sell(self, symbol: str, quantity: float) -> bool:
        """Check if sell order is allowed."""
        position = self.portfolio.get_position(symbol)
        if position is None or position.qty < quantity:
            logger.warning(
                "insufficient_position",
                symbol=symbol,
                have=position.qty if position else 0,
                want=quantity
            )
            return False
        
        return True
    
    async def cancel_all_orders(self) -> None:
        """Cancel all pending orders."""
        try:
            await self.client.cancel_all_orders()
            logger.info("all_orders_cancelled")
        except Exception as e:
            logger.error("cancel_all_orders_failed", error=str(e))
            raise ExecutionError("Failed to cancel orders", order_id="")
    
    async def get_order_status(self, order_id: str) -> Optional[Dict]:
        """Get status of a specific order."""
        try:
            orders = await self.client.get_orders(status="all", limit=100)
            for order in orders:
                if order.get("id") == order_id:
                    return order
            return None
        except Exception as e:
            logger.error("get_order_status_failed", order_id=order_id, error=str(e))
            return None
