#!/usr/bin/env python3
"""
fetch_data.py - download historical bars from Alpaca into a CSV for backtesting.

    python fetch_data.py --symbol SPY --timeframe 15Min --start 2020-01-01
    -> data/SPY_15Min.csv

Uses the same paper API keys as the bot (APCA_API_KEY_ID and
APCA_API_SECRET_KEY). Prices are adjusted for splits and dividends.

The free 'iex' feed only covers trades on the IEX exchange, so its bars are
thinner than the full market. If your account allows it, '--feed sip' gives
full-market historical data.
"""

import argparse
import csv
import os
import sys

from paper_trader import Alpaca, TIMEFRAME


def main():
    ap = argparse.ArgumentParser(description="Download historical bars from Alpaca.")
    ap.add_argument("--symbol", default="SPY")
    ap.add_argument("--timeframe", default=TIMEFRAME, help="e.g. 15Min, 1Hour, 1Day")
    ap.add_argument("--start", default="2020-01-01", help="YYYY-MM-DD")
    ap.add_argument("--end", default=None, help="YYYY-MM-DD (default: now)")
    ap.add_argument("--feed", default="iex", choices=["iex", "sip"])
    ap.add_argument("--regular-hours-only", action="store_true",
                    help="drop pre-market and after-hours bars")
    args = ap.parse_args()

    key = os.environ.get("APCA_API_KEY_ID")
    secret = os.environ.get("APCA_API_SECRET_KEY")
    if not key or not secret:
        sys.exit("Set APCA_API_KEY_ID and APCA_API_SECRET_KEY (paper keys) first.")

    symbol = args.symbol.upper()
    print(f"Downloading {symbol} {args.timeframe} bars from {args.start} ...")
    bars = Alpaca(key, secret).history(symbol, args.timeframe, args.start,
                                       args.end, args.feed)
    if args.regular_hours_only:
        bars = [b for b in bars if is_regular_hours(b["t"])]
    if not bars:
        sys.exit("No bars returned. Check the symbol, dates and feed.")

    os.makedirs("data", exist_ok=True)
    path = os.path.join("data", f"{symbol}_{args.timeframe}.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "open", "high", "low", "close", "volume"])
        for b in bars:
            w.writerow([b["t"], b["o"], b["h"], b["l"], b["c"], b["v"]])
    print(f"Saved {len(bars):,} bars to {path} ({bars[0]['t'][:10]} to {bars[-1]['t'][:10]})")


def is_regular_hours(t):
    """True for bars starting 09:30-15:59 New York time."""
    from datetime import datetime
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        tz = ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        sys.exit("Windows needs time-zone data for this option: pip install tzdata")
    ny = datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(tz)
    minutes = ny.hour * 60 + ny.minute
    return 9 * 60 + 30 <= minutes < 16 * 60


if __name__ == "__main__":
    main()
