#!/usr/bin/env python3
"""Cancel all open orders."""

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
            print("No open orders to cancel.")
            return
        
        print(f"Cancelling {len(orders)} open orders...")
        await client.cancel_all_orders()
        print("All orders cancelled.")


if __name__ == "__main__":
    asyncio.run(main())
