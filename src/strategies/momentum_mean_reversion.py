"""Momentum + Mean Reversion Hybrid Strategy.

Buys stocks that have declined 10-20% over 30 days but show
momentum reversal signals (RSI bounce or SMA cross).
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

from api.alpaca_client import AlpacaClient
from strategies.base import Signal, SignalAction, Strategy, StrategyContext
from strategies.indicators import (
    calculate_average_volume,
    calculate_price_change,
    detect_rsi_reversal,
    detect_sma_cross,
    get_high_low_range,
)
from utils.logging import get_logger

logger = get_logger(__name__)

# S&P 500 large cap universe
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA",
    "JNJ", "UNH", "PFE", "ABBV", "MRK", "TMO",
    "BRK.B", "JPM", "V", "MA", "BAC", "WFC",
    "WMT", "COST", "PG", "KO", "PEP", "MCD", "HD",
    "XOM", "CVX", "CAT", "BA", "GE", "RTX",
    "VZ", "T", "DIS", "NFLX", "CMCSA",
    "LIN", "NEE", "DUK", "SO",
    "ADBE", "CRM", "ACN", "IBM", "ORCL", "CSCO",
    "ABT", "DHR", "BMY", "LLY",
    "SPGI", "GS", "MS", "BLK",
    "NKE", "SBUX", "LOW", "TGT",
    "UPS", "FDX", "LMT", "HON",
]


@dataclass
class PositionTracker:
    """Track position state for exit rules."""
    symbol: str
    entry_price: float
    entry_date: datetime
    quantity: int
    highest_price: float = field(default=0.0)
    trailing_stop_price: float = field(default=0.0)
    
    def __post_init__(self):
        if self.highest_price == 0.0:
            self.highest_price = self.entry_price
        if self.trailing_stop_price == 0.0:
            # Initial trailing stop 8% below entry
            self.trailing_stop_price = self.entry_price * 0.92
    
    def update_high(self, current_price: float) -> None:
        """Update highest price and trailing stop."""
        if current_price > self.highest_price:
            self.highest_price = current_price
            # Update trailing stop to 8% below new high
            self.trailing_stop_price = current_price * 0.92
    
    def check_exit(
        self,
        current_price: float,
        target_price: float,  # 30-day high - 5%
        hard_stop: float  # entry - 10%
    ) -> Tuple[bool, str]:
        """Check if position should be exited.
        
        Returns:
            Tuple of (should_exit, reason)
        """
        # Update trailing stop
        self.update_high(current_price)
        
        # Check take profit - target price
        if current_price >= target_price:
            return True, f"take_profit_target ({current_price:.2f} >= {target_price:.2f})"
        
        # Check 15% gain
        gain_pct = (current_price - self.entry_price) / self.entry_price
        if gain_pct >= 0.15:
            return True, f"take_profit_15pct ({gain_pct:.1%})"
        
        # Check hard stop
        if current_price <= hard_stop:
            return True, f"stop_loss_hard ({current_price:.2f} <= {hard_stop:.2f})"
        
        # Check trailing stop
        if current_price <= self.trailing_stop_price:
            return True, f"stop_loss_trailing ({current_price:.2f} <= {self.trailing_stop_price:.2f})"
        
        # Time stop - exit if held > 60 days
        days_held = (datetime.now() - self.entry_date).days
        if days_held > 60:
            return True, f"time_stop ({days_held} days)"
        
        return False, ""


class MomentumMeanReversionStrategy(Strategy):
    """Momentum + Mean Reversion Hybrid Strategy.
    
    Entry:
    - Price down 10-20% over 30 days
    - RSI(14) bouncing from oversold (<30) OR 5/20 SMA bullish cross
    - Volume > 1M avg daily
    - Sector diversification (max 3 per sector)
    
    Exit:
    - Take profit at 90% of 30-day high
    - Hard stop at -10%
    - Trailing stop at -8% from high
    - Time stop after 60 days
    """
    
    def __init__(
        self,
        name: str = "MomentumMeanReversion",
        context: Optional[StrategyContext] = None,
        total_budget: float = 10000.0,
        max_positions: int = 8,
        max_per_position: float = 2000.0,
        min_cash_reserve: float = 0.20,
        universe: Optional[List[str]] = None,
        **kwargs
    ):
        """Initialize strategy.
        
        Args:
            name: Strategy name
            context: Strategy context
            total_budget: Maximum capital to deploy
            max_positions: Max number of positions
            max_per_position: Max dollar amount per position
            min_cash_reserve: Min cash reserve as decimal
            universe: List of symbols to trade
        """
        super().__init__(name, context or StrategyContext(None, None), **kwargs)
        
        self.total_budget = total_budget
        self.max_positions = max_positions
        self.max_per_position = max_per_position
        self.min_cash_reserve = min_cash_reserve
        self.universe = universe or DEFAULT_UNIVERSE
        
        # Position tracking
        self.positions: Dict[str, PositionTracker] = {}
        self.sector_counts: Dict[str, int] = {}
        
        # Screening parameters
        self.min_decline = 0.10  # 10%
        self.max_decline = 0.30  # 30%
        self.min_volume = 1_000_000
        self.oversold_rsi = 30
        self.max_sector_positions = 3
        
        logger.info(
            "strategy_initialized",
            name=name,
            budget=total_budget,
            max_positions=max_positions,
            max_per_position=max_per_position
        )
    
    async def screen_candidates(
        self,
        alpaca_client: AlpacaClient
    ) -> List[Dict]:
        """Screen universe for potential buy candidates.
        
        Args:
            alpaca_client: Alpaca API client
            
        Returns:
            List of candidate dictionaries with symbol, metrics
        """
        candidates = []
        
        # Use yesterday's data to avoid SIP subscription requirements
        # Free tier can access data from previous days but not today's real-time data
        yesterday = datetime.now() - timedelta(days=1)
        end = yesterday
        start = end - timedelta(days=45)  # Get extra data for indicators
        
        logger.info("screening_with_delayed_data", end_date=end.strftime("%Y-%m-%d"))
        
        for symbol in self.universe:
            try:
                # Fetch historical data (delayed/yesterday's data)
                bars = await alpaca_client.get_bars(
                    symbol=symbol,
                    timeframe="1Day",
                    start=start.strftime("%Y-%m-%d"),
                    end=end.strftime("%Y-%m-%d")
                )
                
                if len(bars) < 30:
                    continue
                
                df = pd.DataFrame(bars)
                if df.empty or len(df) < 30:
                    continue
                
                # Calculate metrics
                closes = df['close']
                volumes = df['volume']
                
                # 30-day price change
                price_change = calculate_price_change(closes, 30)
                
                # Volume check
                avg_volume = calculate_average_volume(volumes, 30)
                if avg_volume < self.min_volume:
                    continue
                
                # Price decline filter (10-30% decline)
                if not (self.min_decline <= -price_change <= self.max_decline):
                    continue
                
                # Momentum check - RSI reversal
                is_oversold, reversal = detect_rsi_reversal(closes, self.oversold_rsi)
                rsi_signal = reversal == 'up'
                
                # Alternative momentum - SMA cross
                sma_cross = detect_sma_cross(closes, 5, 20)
                sma_signal = sma_cross == 'bullish'
                
                # Need either RSI reversal OR SMA bullish cross
                if not (rsi_signal or sma_signal):
                    continue
                
                # Calculate target prices
                high_30d, low_30d = get_high_low_range(closes, 30)
                current_price = closes.iloc[-1]
                target_price = high_30d * 0.95  # 95% of 30-day high
                
                candidate = {
                    'symbol': symbol,
                    'price': current_price,
                    'price_change_30d': price_change,
                    'high_30d': high_30d,
                    'low_30d': low_30d,
                    'target_price': target_price,
                    'avg_volume': avg_volume,
                    'rsi_signal': rsi_signal,
                    'sma_signal': sma_signal,
                    'score': -price_change  # Higher score = bigger decline (more value)
                }
                
                candidates.append(candidate)
                
                logger.debug(
                    "candidate_found",
                    symbol=symbol,
                    price_change=price_change,
                    rsi_signal=rsi_signal,
                    sma_signal=sma_signal
                )
                
                # Rate limiting
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.debug("screening_error", symbol=symbol, error=str(e))
                continue
        
        # Sort by score (descending) - prefer larger declines within range
        candidates.sort(key=lambda x: x['score'], reverse=True)
        
        logger.info("screening_complete", candidates_found=len(candidates))
        return candidates
    
    def can_add_position(self, symbol: str) -> Tuple[bool, str]:
        """Check if new position can be added.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Tuple of (can_add, reason)
        """
        # Check max positions
        if len(self.positions) >= self.max_positions:
            return False, f"max_positions ({len(self.positions)}/{self.max_positions})"
        
        # Check not already owned
        if symbol in self.positions:
            return False, "already_owned"
        
        # Check sector diversification (using first letter as proxy)
        sector = symbol[0]
        if self.sector_counts.get(sector, 0) >= self.max_sector_positions:
            return False, f"sector_limit ({sector}: {self.sector_counts.get(sector, 0)})"
        
        # Check budget
        cash = self.context.portfolio.get_buying_power() if self.context.portfolio else 100000
        invested = sum(p.quantity * p.highest_price for p in self.positions.values())
        if invested >= self.total_budget * (1 - self.min_cash_reserve):
            return False, "budget_limit"
        
        return True, "ok"
    
    async def generate_buy_signals(
        self,
        alpaca_client: AlpacaClient
    ) -> List[Signal]:
        """Generate buy signals for qualified candidates.
        
        Args:
            alpaca_client: Alpaca API client
            
        Returns:
            List of buy signals
        """
        signals = []
        candidates = await self.screen_candidates(alpaca_client)
        
        for candidate in candidates:
            symbol = candidate['symbol']
            price = candidate['price']
            
            # Check if we can add position
            can_add, reason = self.can_add_position(symbol)
            if not can_add:
                logger.debug("skip_candidate", symbol=symbol, reason=reason)
                continue
            
            # Calculate position size
            position_size = min(self.max_per_position, self.total_budget * 0.125)  # ~12.5% per pos
            quantity = int(position_size / price)
            
            if quantity <= 0:
                logger.debug("insufficient_funds", symbol=symbol, price=price)
                continue
            
            signal = Signal(
                symbol=symbol,
                action=SignalAction.BUY,
                quantity=quantity,
                confidence=0.75 if candidate['rsi_signal'] and candidate['sma_signal'] else 0.60,
                metadata={
                    'entry_price': price,
                    'target_price': candidate['target_price'],
                    'hard_stop': price * 0.90,
                    'price_change_30d': candidate['price_change_30d'],
                    'rsi_signal': candidate['rsi_signal'],
                    'sma_signal': candidate['sma_signal'],
                    'strategy': 'momentum_mean_reversion'
                }
            )
            
            signals.append(signal)
            
            # Update sector count
            sector = symbol[0]
            self.sector_counts[sector] = self.sector_counts.get(sector, 0) + 1
            
            logger.info(
                "buy_signal_generated",
                symbol=symbol,
                quantity=quantity,
                price=price,
                target=candidate['target_price']
            )
            
            # Stop once we have enough signals
            if len(signals) >= self.max_positions - len(self.positions):
                break
        
        return signals
    
    async def check_exits(
        self,
        alpaca_client: AlpacaClient
    ) -> List[Signal]:
        """Check existing positions for exit conditions.
        
        Args:
            alpaca_client: Alpaca API client
            
        Returns:
            List of sell signals
        """
        signals = []
        
        for symbol, tracker in list(self.positions.items()):
            try:
                # Get yesterday's closing price (delayed data for free tier)
                yesterday = datetime.now() - timedelta(days=1)
                bars = await alpaca_client.get_bars(
                    symbol=symbol,
                    timeframe="1Day",
                    start=(yesterday - timedelta(days=5)).strftime("%Y-%m-%d"),
                    end=yesterday.strftime("%Y-%m-%d")
                )
                
                if not bars:
                    continue
                
                # Use the most recent bar (yesterday's close)
                current_price = bars[-1]['close']
                
                # Calculate target (90% of 30-day high at entry)
                target_price = tracker.highest_price * 0.95
                hard_stop = tracker.entry_price * 0.90
                
                # Check exit conditions
                should_exit, reason = tracker.check_exit(
                    current_price,
                    target_price,
                    hard_stop
                )
                
                if should_exit:
                    signal = Signal(
                        symbol=symbol,
                        action=SignalAction.SELL,
                        quantity=tracker.quantity,
                        confidence=1.0,
                        metadata={
                            'exit_reason': reason,
                            'entry_price': tracker.entry_price,
                            'current_price': current_price,
                            'days_held': (datetime.now() - tracker.entry_date).days,
                            'pnl': (current_price - tracker.entry_price) * tracker.quantity
                        }
                    )
                    signals.append(signal)
                    
                    logger.info(
                        "sell_signal_generated",
                        symbol=symbol,
                        reason=reason,
                        current_price=current_price,
                        entry_price=tracker.entry_price
                    )
                
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error("exit_check_error", symbol=symbol, error=str(e))
                continue
        
        return signals
    
    def on_order_fill(self, order: Dict) -> None:
        """Track fills and update position state.
        
        Args:
            order: Order fill details
        """
        symbol = order.get('symbol')
        side = order.get('side')
        qty = float(order.get('filled_qty', 0))
        price = float(order.get('filled_avg_price', 0))
        
        if side == 'buy' and qty > 0:
            # Add to positions
            self.positions[symbol] = PositionTracker(
                symbol=symbol,
                entry_price=price,
                entry_date=datetime.now(),
                quantity=int(qty)
            )
            
            logger.info("position_added", symbol=symbol, qty=qty, price=price)
            
        elif side == 'sell' and symbol in self.positions:
            # Remove from positions
            del self.positions[symbol]
            
            # Decrement sector count
            sector = symbol[0]
            if sector in self.sector_counts:
                self.sector_counts[sector] -= 1
            
            logger.info("position_removed", symbol=symbol, qty=qty, price=price)
    
    def on_bar(self, symbol: str, bar: pd.Series) -> List[Signal]:
        """Process a new bar (required by Strategy base class).
        
        This strategy uses async batch processing instead of per-bar processing.
        See generate_buy_signals() and check_exits() for the actual logic.
        
        Args:
            symbol: Stock symbol
            bar: OHLCV bar data
            
        Returns:
            Empty list (signals generated via async methods)
        """
        return []
    
    def get_portfolio_summary(self) -> Dict:
        """Get strategy portfolio summary."""
        total_invested = sum(
            p.quantity * p.entry_price for p in self.positions.values()
        )
        
        return {
            'strategy': self.name,
            'total_budget': self.total_budget,
            'invested': total_invested,
            'cash_reserved': self.total_budget - total_invested,
            'position_count': len(self.positions),
            'max_positions': self.max_positions,
            'positions': {
                symbol: {
                    'entry_price': p.entry_price,
                    'quantity': p.quantity,
                    'days_held': (datetime.now() - p.entry_date).days,
                    'highest_price': p.highest_price,
                    'trailing_stop': p.trailing_stop_price
                }
                for symbol, p in self.positions.items()
            }
        }
