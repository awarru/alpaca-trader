"""Technical indicators for trading strategies."""

from typing import List, Optional, Tuple

import numpy as np
import pandas as pd


def calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index (RSI).
    
    Args:
        prices: Series of closing prices
        period: RSI period (default 14)
        
    Returns:
        Series with RSI values (0-100)
    """
    delta = prices.diff()
    
    # Separate gains and losses
    gains = delta.where(delta > 0, 0)
    losses = -delta.where(delta < 0, 0)
    
    # Calculate average gains and losses
    avg_gains = gains.rolling(window=period, min_periods=1).mean()
    avg_losses = losses.rolling(window=period, min_periods=1).mean()
    
    # Calculate RS and RSI
    rs = avg_gains / avg_losses
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_sma(prices: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average (SMA).
    
    Args:
        prices: Series of prices
        period: SMA period
        
    Returns:
        Series with SMA values
    """
    return prices.rolling(window=period, min_periods=1).mean()


def calculate_ema(prices: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average (EMA).
    
    Args:
        prices: Series of prices
        period: EMA period
        
    Returns:
        Series with EMA values
    """
    return prices.ewm(span=period, adjust=False).mean()


def detect_sma_cross(
    prices: pd.Series,
    fast_period: int = 5,
    slow_period: int = 20
) -> Optional[str]:
    """Detect SMA crossover.
    
    Args:
        prices: Series of closing prices
        fast_period: Fast SMA period
        slow_period: Slow SMA period
        
    Returns:
        'bullish' if fast crosses above slow
        'bearish' if fast crosses below slow
        None if no cross
    """
    fast_sma = calculate_sma(prices, fast_period)
    slow_sma = calculate_sma(prices, slow_period)
    
    # Current and previous values
    fast_curr = fast_sma.iloc[-1]
    fast_prev = fast_sma.iloc[-2] if len(fast_sma) > 1 else fast_curr
    slow_curr = slow_sma.iloc[-1]
    slow_prev = slow_sma.iloc[-2] if len(slow_sma) > 1 else slow_curr
    
    # Check for cross
    if fast_prev <= slow_prev and fast_curr > slow_curr:
        return 'bullish'
    elif fast_prev >= slow_prev and fast_curr < slow_curr:
        return 'bearish'
    
    return None


def detect_rsi_reversal(
    prices: pd.Series,
    oversold: float = 30,
    period: int = 14
) -> Tuple[bool, Optional[str]]:
    """Detect RSI reversal from oversold condition.
    
    Args:
        prices: Series of closing prices
        oversold: Oversold threshold (default 30)
        period: RSI period
        
    Returns:
        Tuple of (is_oversold, reversal_direction)
        reversal_direction is 'up' if RSI rising from oversold
    """
    rsi = calculate_rsi(prices, period)
    
    if len(rsi) < 3:
        return False, None
    
    current_rsi = rsi.iloc[-1]
    prev_rsi = rsi.iloc[-2]
    prev2_rsi = rsi.iloc[-3]
    
    # Check if RSI was oversold and is now rising
    was_oversold = prev_rsi <= oversold or prev2_rsi <= oversold
    is_rising = current_rsi > prev_rsi
    
    if was_oversold and is_rising:
        return True, 'up'
    
    return current_rsi <= oversold, None


def calculate_price_change(prices: pd.Series, lookback: int = 30) -> float:
    """Calculate price change over lookback period.
    
    Args:
        prices: Series of closing prices
        lookback: Number of periods to look back
        
    Returns:
        Price change as decimal (e.g., -0.15 for 15% decline)
    """
    if len(prices) < lookback:
        return 0.0
    
    current = prices.iloc[-1]
    previous = prices.iloc[-lookback]
    
    return (current - previous) / previous


def calculate_average_volume(volumes: pd.Series, period: int = 30) -> float:
    """Calculate average volume.
    
    Args:
        volumes: Series of volume data
        period: Period for averaging
        
    Returns:
        Average volume
    """
    return volumes.tail(period).mean()


def get_high_low_range(prices: pd.Series, lookback: int = 30) -> Tuple[float, float]:
    """Get high and low prices over lookback period.
    
    Args:
        prices: Series of prices
        lookback: Number of periods
        
    Returns:
        Tuple of (high_30d, low_30d)
    """
    recent = prices.tail(lookback)
    return recent.max(), recent.min()
