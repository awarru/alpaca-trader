"""Portfolio manager for tracking positions and account state."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Position:
    """Represents a single position in a security."""
    symbol: str
    qty: float
    avg_entry_price: float
    market_value: float = 0.0
    unrealized_pl: float = 0.0
    unrealized_plpc: float = 0.0
    current_price: float = 0.0
    last_updated: datetime = field(default_factory=datetime.now)
    
    def update_market_data(self, current_price: float) -> None:
        """Update position with current market price.
        
        Args:
            current_price: Current market price
        """
        self.current_price = current_price
        self.market_value = self.qty * current_price
        cost_basis = self.qty * self.avg_entry_price
        self.unrealized_pl = self.market_value - cost_basis
        if cost_basis > 0:
            self.unrealized_plpc = self.unrealized_pl / cost_basis
        self.last_updated = datetime.now()
    
    def add_shares(self, qty: float, price: float) -> None:
        """Add shares to position (average down/up).
        
        Args:
            qty: Quantity to add
            price: Purchase price
        """
        total_cost = (self.qty * self.avg_entry_price) + (qty * price)
        self.qty += qty
        if self.qty > 0:
            self.avg_entry_price = total_cost / self.qty
        self.update_market_data(price)
    
    def remove_shares(self, qty: float, price: float) -> float:
        """Remove shares from position.
        
        Args:
            qty: Quantity to remove
            price: Sale price
            
        Returns:
            Realized P&L from sale
        """
        if qty > self.qty:
            qty = self.qty
        
        realized_pl = qty * (price - self.avg_entry_price)
        self.qty -= qty
        
        if self.qty == 0:
            self.avg_entry_price = 0.0
        
        self.update_market_data(price)
        return realized_pl


class PortfolioManager:
    """Manages portfolio state including positions and cash.
    
    Tracks:
    - Current positions
    - Cash balance
    - Total equity
    - Realized and unrealized P&L
    """
    
    def __init__(self, initial_cash: float = 100000.0):
        """Initialize portfolio manager.
        
        Args:
            initial_cash: Starting cash balance
        """
        self.cash = initial_cash
        self.initial_cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.realized_pl = 0.0
        self._total_equity = initial_cash
        
        logger.info(
            "portfolio_initialized",
            initial_cash=initial_cash
        )
    
    def has_position(self, symbol: str) -> bool:
        """Check if portfolio has a position in symbol.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            True if position exists and has quantity > 0
        """
        return symbol in self.positions and self.positions[symbol].qty > 0
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """Get position for symbol.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Position object or None
        """
        return self.positions.get(symbol)
    
    def get_all_positions(self) -> List[Position]:
        """Get all open positions.
        
        Returns:
            List of Position objects
        """
        return [p for p in self.positions.values() if p.qty > 0]
    
    def get_position_symbols(self) -> List[str]:
        """Get list of symbols with open positions.
        
        Returns:
            List of stock symbols
        """
        return [p.symbol for p in self.get_all_positions()]
    
    def get_total_equity(self) -> float:
        """Calculate total portfolio equity.
        
        Returns:
            Cash + market value of all positions
        """
        position_value = sum(p.market_value for p in self.positions.values())
        return self.cash + position_value
    
    def get_buying_power(self) -> float:
        """Get available buying power.
        
        Returns:
            Cash available for new purchases
        """
        return self.cash
    
    def update_position(self, symbol: str, qty: float, price: float, 
                       side: str, timestamp: Optional[datetime] = None) -> None:
        """Update position from order fill.
        
        Args:
            symbol: Stock symbol
            qty: Quantity filled
            price: Fill price
            side: 'buy' or 'sell'
            timestamp: Fill timestamp
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        trade_value = qty * price
        
        if side == "buy":
            # Deduct cash
            self.cash -= trade_value
            
            # Update or create position
            if symbol not in self.positions:
                self.positions[symbol] = Position(
                    symbol=symbol,
                    qty=0,
                    avg_entry_price=0.0
                )
            
            self.positions[symbol].add_shares(qty, price)
            
            logger.info(
                "position_increased",
                symbol=symbol,
                qty=qty,
                price=price,
                cash_remaining=self.cash
            )
            
        elif side == "sell":
            if symbol not in self.positions:
                logger.warning("sell_without_position", symbol=symbol)
                return
            
            # Calculate realized P&L
            realized_pl = self.positions[symbol].remove_shares(qty, price)
            self.realized_pl += realized_pl
            
            # Add cash
            self.cash += trade_value
            
            logger.info(
                "position_decreased",
                symbol=symbol,
                qty=qty,
                price=price,
                realized_pl=realized_pl,
                cash=self.cash
            )
        
        self._total_equity = self.get_total_equity()
    
    def update_market_prices(self, prices: Dict[str, float]) -> None:
        """Update all positions with current market prices.
        
        Args:
            prices: Dictionary of symbol -> price
        """
        for symbol, price in prices.items():
            if symbol in self.positions:
                self.positions[symbol].update_market_data(price)
        
        self._total_equity = self.get_total_equity()
    
    def get_portfolio_summary(self) -> Dict:
        """Get portfolio summary for reporting.
        
        Returns:
            Dictionary with portfolio statistics
        """
        positions = self.get_all_positions()
        total_position_value = sum(p.market_value for p in positions)
        total_unrealized_pl = sum(p.unrealized_pl for p in positions)
        
        return {
            "cash": self.cash,
            "position_value": total_position_value,
            "total_equity": self._total_equity,
            "realized_pl": self.realized_pl,
            "unrealized_pl": total_unrealized_pl,
            "total_return": self._total_equity - self.initial_cash,
            "total_return_pct": (self._total_equity - self.initial_cash) / self.initial_cash if self.initial_cash > 0 else 0,
            "position_count": len(positions),
            "buying_power": self.get_buying_power()
        }
    
    def can_trade(self, symbol: str, qty: float, price: float, side: str) -> bool:
        """Check if trade is possible given current portfolio state.
        
        Args:
            symbol: Stock symbol
            qty: Quantity to trade
            price: Trade price
            side: 'buy' or 'sell'
            
        Returns:
            True if trade can be executed
        """
        if side == "buy":
            return self.cash >= (qty * price)
        elif side == "sell":
            position = self.get_position(symbol)
            return position is not None and position.qty >= qty
        return False
