"""Data ingestion system for historical and real-time market data."""

import asyncio
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Union

import aiohttp
import pandas as pd
from alpaca_trade_api.entity import Bar

from api.alpaca_client import AlpacaClient
from utils.config import DataConfig, get_settings
from utils.exceptions import DataError
from utils.logging import LoggerMixin, get_logger

logger = get_logger(__name__)


@dataclass
class OHLCV:
    """OHLCV (Open, High, Low, Close, Volume) data point."""
    timestamp: datetime
    symbol: str
    timeframe: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    
    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume
        }
    
    @classmethod
    def from_bar(cls, bar: Bar, symbol: str, timeframe: str) -> "OHLCV":
        return cls(
            timestamp=bar.t,
            symbol=symbol,
            timeframe=timeframe,
            open=float(bar.o),
            high=float(bar.h),
            low=float(bar.l),
            close=float(bar.c),
            volume=int(bar.v)
        )


class DataStorage(LoggerMixin):
    """SQLite-based data storage for caching market data."""
    
    def __init__(self, db_path: Optional[str] = None):
        config = get_settings().data
        self.db_path = db_path or config.database_path
        self._ensure_db_exists()
    
    def _ensure_db_exists(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ohlcv_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(timestamp, symbol, timeframe)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ohlcv_symbol_timeframe 
                ON ohlcv_data(symbol, timeframe)
            """)
            conn.commit()
    
    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def store_bars(self, bars: List[OHLCV]) -> int:
        if not bars:
            return 0
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            inserted = 0
            for bar in bars:
                try:
                    cursor.execute("""
                        INSERT OR REPLACE INTO ohlcv_data 
                        (timestamp, symbol, timeframe, open, high, low, close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        bar.timestamp.isoformat(), bar.symbol, bar.timeframe,
                        bar.open, bar.high, bar.low, bar.close, bar.volume
                    ))
                    inserted += 1
                except sqlite3.Error as e:
                    self.logger.error("Failed to store bar", error=str(e), symbol=bar.symbol)
            conn.commit()
            return inserted
    
    def get_bars(self, symbol: str, timeframe: str,
                 start: Optional[datetime] = None, end: Optional[datetime] = None,
                 limit: Optional[int] = None) -> pd.DataFrame:
        query = """SELECT * FROM ohlcv_data WHERE symbol = ? AND timeframe = ?"""
        params = [symbol, timeframe]
        
        if start:
            query += " AND timestamp >= ?"
            params.append(start.isoformat())
        if end:
            query += " AND timestamp <= ?"
            params.append(end.isoformat())
        query += " ORDER BY timestamp ASC"
        if limit:
            query += f" LIMIT {limit}"
        
        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn, params=params)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df


class DataIngestion(LoggerMixin):
    """Data ingestion system for fetching and caching market data."""
    
    TIMEFRAME_MAP = {"1Min": "1Min", "5Min": "5Min", "15Min": "15Min",
                     "1Hour": "1Hour", "1Day": "1Day"}
    
    def __init__(self, alpaca_client: Optional[AlpacaClient] = None,
                 storage: Optional[DataStorage] = None,
                 config: Optional[DataConfig] = None):
        self.config = config or get_settings().data
        self.client = alpaca_client or AlpacaClient()
        self.storage = storage or DataStorage(self.config.database_path)
    
    async def fetch_historical_bars(self, symbol: str, timeframe: str = "1Day",
                                     start: Optional[Union[datetime, str]] = None,
                                     end: Optional[Union[datetime, str]] = None,
                                     limit: int = 1000) -> pd.DataFrame:
        if start is None:
            start = datetime.now() - timedelta(days=self.config.default_lookback_days)
        if isinstance(start, str):
            start = pd.to_datetime(start)
        if end is None:
            end = datetime.now()
        if isinstance(end, str):
            end = pd.to_datetime(end)
        
        bars = await self.client.get_bars(symbol, timeframe, 
                                           start.isoformat(), end.isoformat(), limit)
        df = pd.DataFrame(bars)
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df
