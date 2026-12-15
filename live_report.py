#!/usr/bin/env python3
"""
live_report.py - what actually happened on the paper account.

    python live_report.py --symbol SPY

Pulls the bot's filled orders straight from Alpaca (so nothing needs to be
saved between GitHub Actions runs), pairs each buy with the next sell, and
compares the result with simply holding the same-sized position over the
same dates. Prints a table and saves results/live_trades.csv.
"""

import argparse
import csv
import os
import sys

from paper_trader import Alpaca


def pair_round_trips(orders):
    """Turn filled orders (oldest first) into buy->sell round trips."""
    trips, open_buy = [], None
    for o in orders:
        side, qty = o["side"], float(o["filled_qty"])
        price, when = float(o["filled_avg_price"]), o["filled_at"]
        if side == "buy" and open_buy is None:
            open_buy = {"time": when, "qty": qty, "price": price}
        elif side == "sell" and open_buy is not None:
            q = min(qty, open_buy["qty"])
            trips.append({
                "entry_time": open_buy["time"], "exit_time": when, "qty": q,
                "entry_price": open_buy["price"], "exit_price": price,
                "pnl": q * (price - open_buy["price"]),
            })
            open_buy = None
    return trips, open_buy


def main():
    ap = argparse.ArgumentParser(description="Report on the bot's live paper trades.")
    ap.add_argument("--symbol", default="SPY")
    args = ap.parse_args()

    key = os.environ.get("APCA_API_KEY_ID")
    secret = os.environ.get("APCA_API_SECRET_KEY")
    if not key or not secret:
        sys.exit("Set APCA_API_KEY_ID and APCA_API_SECRET_KEY (paper keys) first.")
    api = Alpaca(key, secret)
    symbol = args.symbol.upper()

    orders = api.filled_orders(symbol)
    if not orders:
        sys.exit(f"No filled {symbol} orders found on this paper account.")
    trips, still_open = pair_round_trips(orders)

    print(f"{len(orders)} filled {symbol} orders, {len(trips)} completed round trips\n")
    print(f"  {'Bought':<20}{'Sold':<20}{'Qty':>5}{'In':>9}{'Out':>9}{'P&L':>10}")
    for t in trips:
        print(f"  {t['entry_time'][:16]:<20}{t['exit_time'][:16]:<20}{t['qty']:>5.0f}"
              f"{t['entry_price']:>9.2f}{t['exit_price']:>9.2f}{t['pnl']:>+10.2f}")

    total = sum(t["pnl"] for t in trips)
    wins = [t for t in trips if t["pnl"] > 0]
    print(f"\n  Total realised P&L: ${total:+,.2f}")
    if trips:
        print(f"  Win rate: {len(wins) / len(trips):.0%} ({len(wins)}/{len(trips)})")

    # Benchmark: hold the typical position size from the first buy until now.
    first = orders[0]
    if first["side"] == "buy":
        qty = sum(t["qty"] for t in trips) / len(trips) if trips else float(first["filled_qty"])
        start_price = float(first["filled_avg_price"])
        recent = api.history(symbol, "1Day", first["filled_at"][:10])
        if recent:
            last = recent[-1]["c"]
            print(f"\n  Benchmark: holding {qty:.0f} {symbol} from {first['filled_at'][:10]} "
                  f"(${start_price:.2f}) to the last close (${last:.2f}) "
                  f"would be ${qty * (last - start_price):+,.2f}")
    if still_open:
        print(f"\n  Still holding {still_open['qty']:.0f} shares bought at "
              f"${still_open['price']:.2f} (not counted above).")

    os.makedirs("results", exist_ok=True)
    path = os.path.join("results", "live_trades.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trips[0]) if trips else ["pnl"])
        w.writeheader()
        w.writerows(trips)
    print(f"\n  Saved {path}")


if __name__ == "__main__":
    main()
