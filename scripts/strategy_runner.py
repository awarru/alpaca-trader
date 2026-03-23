#!/usr/bin/env python3
"""Strategy runner and P&L reporter for heartbeat integration."""

import asyncio
import sys
from datetime import datetime
from pathlib import Path

src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from api.alpaca_client import AlpacaClient
from execution.engine import ExecutionEngine
from portfolio.manager import PortfolioManager
from strategies.momentum_mean_reversion import MomentumMeanReversionStrategy
from strategies.base import StrategyContext
from utils.config import AlpacaConfig, get_settings
from utils.logging import get_logger

logger = get_logger(__name__)

TELEGRAM_TARGET = "8289954477"


async def get_strategy_pnl(alpaca_client: AlpacaClient, strategy_name: str = "MomentumMeanReversion") -> dict:
    """Get P&L for positions managed by this strategy."""
    try:
        account = await alpaca_client.get_account()
        positions = await alpaca_client.get_positions()
        
        total_invested = 0.0
        current_value = 0.0
        position_details = []
        
        for pos in positions:
            qty = float(pos.qty)
            entry_price = float(pos.avg_entry_price)
            current_price = float(pos.current_price)
            market_value = float(pos.market_value)
            unrealized_pl = float(pos.unrealized_pl)
            unrealized_plpc = float(pos.unrealized_plpc)
            cost_basis = qty * entry_price
            
            total_invested += cost_basis
            current_value += market_value
            
            position_details.append({
                'symbol': pos.symbol,
                'qty': qty,
                'entry_price': entry_price,
                'current_price': current_price,
                'market_value': market_value,
                'unrealized_pnl': unrealized_pl,
                'pnl_pct': unrealized_plpc * 100
            })
        
        unrealized_pnl = current_value - total_invested
        
        return {
            'strategy': strategy_name,
            'total_invested': total_invested,
            'current_value': current_value,
            'unrealized_pnl': unrealized_pnl,
            'unrealized_pnl_pct': (unrealized_pnl / total_invested * 100) if total_invested > 0 else 0,
            'cash': float(account.cash),
            'buying_power': float(account.buying_power),
            'portfolio_value': float(account.portfolio_value),
            'position_count': len(positions),
            'positions': position_details,
            'timestamp': datetime.now().isoformat()
        }
    except Exception as e:
        logger.error("pnl_calculation_error", error=str(e))
        return {'strategy': strategy_name, 'error': str(e), 'timestamp': datetime.now().isoformat()}


def format_pnl_message(pnl_data: dict) -> str:
    """Format P&L data for Telegram message."""
    if 'error' in pnl_data:
        return f"❌ Strategy P&L Error: {pnl_data['error']}"
    
    emoji = "🟢" if pnl_data['unrealized_pnl'] >= 0 else "🔴"
    sign = "+" if pnl_data['unrealized_pnl'] >= 0 else ""
    
    lines = [
        f"📊 Strategy P&L: {pnl_data['strategy']}",
        f"",
        f"{emoji} Unrealized P&L: {sign}${pnl_data['unrealized_pnl']:,.2f} ({sign}{pnl_data['unrealized_pnl_pct']:.2f}%)",
        f"💰 Invested: ${pnl_data['total_invested']:,.2f}",
        f"📈 Current Value: ${pnl_data['current_value']:,.2f}",
        f"💵 Cash: ${pnl_data['cash']:,.2f}",
        f"💳 Buying Power: ${pnl_data['buying_power']:,.2f}",
        f"📊 Portfolio Value: ${pnl_data['portfolio_value']:,.2f}",
        f"",
        f"Positions: {pnl_data['position_count']}",
    ]
    
    if pnl_data['positions']:
        lines.append("")
        lines.append("📋 Positions:")
        for pos in pnl_data['positions']:
            pos_emoji = "🟢" if pos['unrealized_pnl'] >= 0 else "🔴"
            pos_sign = "+" if pos['unrealized_pnl'] >= 0 else ""
            lines.append(f"  {pos_emoji} {pos['symbol']}: {pos['qty']:.0f} shares | "
                        f"{pos_sign}${pos['unrealized_pnl']:,.2f} ({pos_sign}{pos['pnl_pct']:.1f}%)")
    
    lines.append(f"\nLast updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    return "\n".join(lines)


async def run_strategy_cycle(alpaca_client: AlpacaClient, execute: bool = False) -> dict:
    """Run one cycle of the strategy."""
    try:
        account = await alpaca_client.get_account()
        portfolio = PortfolioManager(initial_cash=float(account.cash))
        
        existing_positions = await alpaca_client.get_positions()
        for pos in existing_positions:
            portfolio.update_position(
                symbol=pos.symbol, qty=float(pos.qty),
                price=float(pos.avg_entry_price), side="buy"
            )
        
        settings = get_settings()
        engine = ExecutionEngine(alpaca_client, portfolio, settings)
        
        context = StrategyContext(portfolio=portfolio, settings=settings)
        strategy = MomentumMeanReversionStrategy(
            name="MomentumMeanReversion",
            context=context,
            total_budget=10000.0, max_positions=8, max_per_position=2000.0
        )
        strategy.start()
        
        results = {'timestamp': datetime.now().isoformat(), 'buys': [], 'sells': [], 'errors': []}
        
        # Check exits first
        sell_signals = await strategy.check_exits(alpaca_client)
        for signal in sell_signals:
            if execute:
                try:
                    result = await engine.execute_signal(signal)
                    if result.get('success'):
                        strategy.on_order_fill({'symbol': signal.symbol, 'side': 'sell',
                                                'filled_qty': signal.quantity,
                                                'filled_avg_price': signal.metadata.get('current_price', 0)})
                        results['sells'].append({'symbol': signal.symbol, 'qty': signal.quantity,
                                                  'reason': signal.metadata.get('exit_reason')})
                except Exception as e:
                    results['errors'].append(f"Sell {signal.symbol}: {str(e)}")
            else:
                results['sells'].append({'symbol': signal.symbol, 'qty': signal.quantity,
                                          'reason': signal.metadata.get('exit_reason'), 'simulated': True})
        
        # Check for entries
        buy_signals = await strategy.generate_buy_signals(alpaca_client)
        for signal in buy_signals:
            if execute:
                try:
                    result = await engine.execute_signal(signal)
                    if result.get('success'):
                        strategy.on_order_fill({'symbol': signal.symbol, 'side': 'buy',
                                                'filled_qty': signal.quantity,
                                                'filled_avg_price': signal.metadata.get('entry_price', 0)})
                        results['buys'].append({'symbol': signal.symbol, 'qty': signal.quantity,
                                                 'price': signal.metadata.get('entry_price')})
                except Exception as e:
                    results['errors'].append(f"Buy {signal.symbol}: {str(e)}")
            else:
                results['buys'].append({'symbol': signal.symbol, 'qty': signal.quantity,
                                        'price': signal.metadata.get('entry_price'), 'simulated': True})
        
        strategy.stop()
        return results
    except Exception as e:
        logger.error("strategy_cycle_error", error=str(e))
        return {'timestamp': datetime.now().isoformat(), 'error': str(e)}


async def main():
    import argparse
    parser = argparse.ArgumentParser(description='Strategy runner and P&L reporter')
    parser.add_argument('--execute', action='store_true', help='Execute trades (default: dry run)')
    parser.add_argument('--pnl-only', action='store_true', help='Only report P&L')
    parser.add_argument('--format', choices=['text', 'json'], default='text', help='Output format')
    args = parser.parse_args()
    
    async with AlpacaClient(AlpacaConfig()) as client:
        if args.pnl_only:
            pnl_data = await get_strategy_pnl(client)
            if args.format == 'json':
                import json
                print(json.dumps(pnl_data, indent=2, default=str))
            else:
                print(format_pnl_message(pnl_data))
        else:
            results = await run_strategy_cycle(client, execute=args.execute)
            if args.format == 'json':
                import json
                print(json.dumps(results, indent=2, default=str))
            else:
                print(f"Strategy Cycle: {results['timestamp']}")
                print(f"Buys: {len(results['buys'])}, Sells: {len(results['sells'])}")


if __name__ == "__main__":
    asyncio.run(main())
