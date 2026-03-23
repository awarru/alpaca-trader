#!/usr/bin/env python3
"""Check open orders."""

import asyncio
import sys
from pathlib import Path

src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from api.alpaca_client import AlpacaClient
from utils.config import AlpacaConfig


async def main():
    async with AlpacaClient(AlpacaConfig()) as client:
        orders = await client.get_orders(status="open")
        
        if not orders:
            print("No open orders.")
            return
        
        print(f"Open Orders: {len(orders)}")
        print("-" * 60)
        
        for order in orders:
            print(f"  {order.symbol}: {order.side} {order.qty} @ {order.type} "
                  f"(ID: {order.id[:8]}...)")


if __name__ == "__main__":
    asyncio.run(main())
