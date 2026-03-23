# Alpaca Trader

A Python-based algorithmic trading framework for Alpaca Markets. Supports multiple trading strategies, P&L reporting, and automated execution.

## Features

- **Multiple Strategy Support**: Framework for implementing and running multiple trading algorithms
- **Current Strategies**:
  - MomentumMeanReversion: Buys oversold stocks with momentum reversal signals
- **P&L Reporting**: Real-time portfolio tracking and reporting
- **Paper Trading**: Test strategies safely with Alpaca's paper trading environment
- **Async API**: High-performance async Alpaca API client with retry logic
- **Risk Management**: Position sizing, stop losses, and portfolio constraints

## Project Structure

```
alpaca-trader/
├── config/                 # Configuration files
│   └── settings.yaml       # Strategy and API settings
├── scripts/                # Executable scripts
│   ├── strategy_runner.py  # Main strategy execution & P&L reporting
│   ├── check_orders.py     # View open orders
│   └── cancel_orders.py    # Cancel all orders
├── src/                    # Source code
│   ├── api/                # Alpaca API client
│   ├── strategies/         # Trading strategies
│   ├── portfolio/          # Portfolio management
│   ├── execution/          # Order execution engine
│   ├── data/               # Data ingestion
│   └── utils/              # Utilities (config, logging, exceptions)
├── logs/                   # Log files
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## Installation

1. Clone the repository:
```bash
cd ~/Development
git clone <repository-url> alpaca-trader
cd alpaca-trader
```

2. Create virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure API credentials:
```bash
cp config/settings.yaml.example config/settings.yaml
# Edit config/settings.yaml with your Alpaca API keys
```

## Configuration

Create `config/settings.yaml` with your Alpaca API credentials:

```yaml
alpaca:
  api_key: "YOUR_API_KEY"
  secret_key: "YOUR_SECRET_KEY"
  paper_trading: true  # Set to false for live trading
  rate_limit: 200      # Requests per minute

strategies:
  momentum_mean_reversion:
    enabled: true
    total_budget: 10000.0
    max_positions: 8
    max_per_position: 2000.0
    min_cash_reserve: 0.20
```

## Usage

### P&L Report Only
```bash
cd ~/Development/alpaca-trader
python scripts/strategy_runner.py --pnl-only
```

### Run Strategy (Dry Run - Simulated)
```bash
python scripts/strategy_runner.py
```

### Run Strategy (Execute Real Trades)
```bash
python scripts/strategy_runner.py --execute
```

### JSON Output
```bash
python scripts/strategy_runner.py --pnl-only --format json
```

## Adding New Strategies

1. Create a new file in `src/strategies/`:
```python
# src/strategies/my_strategy.py
from strategies.base import Strategy, Signal, SignalAction, StrategyContext

class MyStrategy(Strategy):
    def __init__(self, name: str, context: StrategyContext, **kwargs):
        super().__init__(name, context, **kwargs)
        # Your initialization
    
    async def generate_buy_signals(self, alpaca_client) -> List[Signal]:
        # Your buy logic
        pass
    
    async def check_exits(self, alpaca_client) -> List[Signal]:
        # Your exit logic
        pass
```

2. Register in `src/strategies/__init__.py`

3. Add configuration to `config/settings.yaml`

4. Update `scripts/strategy_runner.py` to use your strategy

## Strategy: MomentumMeanReversion

### Entry Criteria
- Price down 10-30% over 30 days
- RSI(14) bouncing from oversold (<30) OR 5/20 SMA bullish cross
- Volume > 1M average daily
- Max 3 positions per sector

### Exit Criteria
- Take profit at 95% of 30-day high
- Hard stop at -10% from entry
- Trailing stop at -8% from highest price
- Time stop after 60 days

### Universe
S&P 500 large-cap stocks (60+ symbols)

## Logging

Logs are written to `logs/trading.log` with structured JSON logging for easy parsing.

## Safety Features

- Paper trading by default
- Position limits and budget constraints
- Sector diversification limits
- Rate limiting and retry logic
- Comprehensive error handling

## License

MIT License - See LICENSE file for details
