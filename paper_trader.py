#!/usr/bin/env python3
"""
paper_trader.py - a simple paper-trading bot (fake money only).

Strategy: moving-average crossover, long only.
  - BUY when the fast moving average crosses above the slow one.
  - SELL when it crosses back below.
This is a teaching strategy, not a money-maker. The point is to learn.

The strategy itself lives in strategy.py, so backtest.py tests exactly the
same rule that runs here.

Two modes
---------
1) Offline practice (no account needed):
       python paper_trader.py --simulate
   Runs the backtester on randomly generated prices and compares the
   strategy with simply buying and holding. For real historical prices use
   fetch_data.py and backtest.py (see README.md).

2) Live paper trading with Alpaca (free, fake money):
       export APCA_API_KEY_ID="your-paper-key"
       export APCA_API_SECRET_KEY="your-paper-secret"
       python paper_trader.py --symbol SPY
   (On Windows PowerShell use:  $env:APCA_API_KEY_ID="..." )
   The bot checks the market every few minutes while it's open, trades
   on crossovers, and logs every trade to trades.csv. Stop with Ctrl+C.

Uses only the Python standard library: nothing to install.
"""

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from strategy import FAST, SLOW, TIMEFRAME, POSITION_FRACTION, sma, signal

# ----------------------------------------------------------------------
# Settings (strategy settings are in strategy.py)
# ----------------------------------------------------------------------
CHECK_EVERY_SECONDS = 300 # how often the bot wakes up (5 minutes)
MAX_DAILY_LOSS = 0.03     # stop trading for the day if equity drops 3%

# Paper-trading endpoint ONLY. The bot refuses to run against anything else.
TRADING_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"
LOG_FILE = "trades.csv"


def timeframe_minutes(tf):
    """'15Min' -> 15, '1Hour' -> 60, '1Day' -> 1440."""
    for suffix, mult in (("Min", 1), ("Hour", 60), ("Day", 1440)):
        if tf.endswith(suffix):
            return int(tf[:-len(suffix)]) * mult
    raise ValueError(f"unknown timeframe {tf!r}")


def completed_bars(bars, now, tf=TIMEFRAME):
    """Drop the newest bar if it hasn't finished yet. A bar stamped t covers
    [t, t + timeframe); deciding on an unfinished bar would act on a price
    that can still change, and wouldn't match the backtest."""
    length = timedelta(minutes=timeframe_minutes(tf))
    return [b for b in bars
            if datetime.fromisoformat(b["t"].replace("Z", "+00:00")) + length <= now]


# ----------------------------------------------------------------------
# Mode 2: Alpaca paper trading
# ----------------------------------------------------------------------
class Alpaca:
    def __init__(self, key, secret):
        if "paper-api" not in TRADING_URL:
            sys.exit("Refusing to run: TRADING_URL is not the paper endpoint.")
        self.headers = {
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "Content-Type": "application/json",
        }

    def _request(self, method, url, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                text = r.read().decode()
                return json.loads(text) if text else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise RuntimeError(f"{method} {url} -> {e.code}: {e.read().decode()}")

    def account(self):
        return self._request("GET", f"{TRADING_URL}/v2/account")

    def clock(self):
        return self._request("GET", f"{TRADING_URL}/v2/clock")

    def position_qty(self, symbol):
        pos = self._request("GET", f"{TRADING_URL}/v2/positions/{symbol}")
        return int(float(pos["qty"])) if pos else 0

    def closes(self, symbol, limit=SLOW + 50):
        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        q = urllib.parse.urlencode({
            "timeframe": TIMEFRAME, "start": start, "limit": limit,
            "sort": "desc", "feed": "iex",   # iex = free data feed
        })
        res = self._request("GET", f"{DATA_URL}/v2/stocks/{symbol}/bars?{q}")
        bars = list(reversed((res or {}).get("bars") or []))
        return [b["c"] for b in completed_bars(bars, now)]

    def history(self, symbol, timeframe, start, end=None, feed="iex"):
        """All bars between start and end (ISO dates), following pages."""
        params = {"timeframe": timeframe, "start": start, "limit": 10000,
                  "adjustment": "all", "feed": feed, "sort": "asc"}
        if end:
            params["end"] = end
        bars, token = [], None
        while True:
            if token:
                params["page_token"] = token
            q = urllib.parse.urlencode(params)
            res = self._request("GET", f"{DATA_URL}/v2/stocks/{symbol}/bars?{q}") or {}
            bars.extend(res.get("bars") or [])
            token = res.get("next_page_token")
            if not token:
                return bars

    def filled_orders(self, symbol=None):
        """Closed orders that actually filled, oldest first."""
        params = {"status": "closed", "limit": 500, "direction": "asc"}
        if symbol:
            params["symbols"] = symbol
        q = urllib.parse.urlencode(params)
        orders = self._request("GET", f"{TRADING_URL}/v2/orders?{q}") or []
        return [o for o in orders if float(o.get("filled_qty") or 0) > 0]

    def portfolio_history(self, period="1A", timeframe="1D"):
        q = urllib.parse.urlencode({"period": period, "timeframe": timeframe})
        return self._request("GET", f"{TRADING_URL}/v2/account/portfolio/history?{q}")

    def market_order(self, symbol, qty, side):
        return self._request("POST", f"{TRADING_URL}/v2/orders", {
            "symbol": symbol, "qty": str(qty), "side": side,
            "type": "market", "time_in_force": "day",
        })


def log_trade(symbol, side, qty, price, equity):
    new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "symbol", "side", "qty", "approx_price", "equity"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    symbol, side, qty, f"{price:.2f}", f"{equity:.2f}"])


def say(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def check_once(api, symbol):
    """One check of the market: trade if there's a signal, then return."""
    clock = api.clock()
    if not clock["is_open"]:
        say(f"Market closed. Next open: {clock['next_open']}")
        return

    acct = api.account()
    equity = float(acct["equity"])
    # last_equity = account value at the previous day's close (from Alpaca)
    start_equity = float(acct.get("last_equity") or equity)
    if equity < start_equity * (1 - MAX_DAILY_LOSS):
        say(f"Daily loss limit hit ({MAX_DAILY_LOSS:.0%}). No trading until tomorrow.")
        return

    closes = api.closes(symbol)
    if len(closes) < SLOW + 1:
        say(f"Not enough price data yet ({len(closes)} bars).")
        return

    price, held, s = closes[-1], api.position_qty(symbol), signal(closes)
    say(f"{symbol} {price:.2f} | fast {sma(closes, FAST):.2f} "
        f"slow {sma(closes, SLOW):.2f} | holding {held} | signal {s} "
        f"| equity ${equity:,.2f}")

    if s == "buy" and held == 0:
        qty = int(equity * POSITION_FRACTION // price)
        if qty > 0:
            api.market_order(symbol, qty, "buy")
            log_trade(symbol, "buy", qty, price, equity)
            say(f"BUY {qty} {symbol} (paper)")
    elif s == "sell" and held > 0:
        api.market_order(symbol, held, "sell")
        log_trade(symbol, "sell", held, price, equity)
        say(f"SELL {held} {symbol} (paper)")


def run_live(symbol, once=False):
    key = os.environ.get("APCA_API_KEY_ID")
    secret = os.environ.get("APCA_API_SECRET_KEY")
    if not key or not secret:
        sys.exit("Set APCA_API_KEY_ID and APCA_API_SECRET_KEY (paper keys) first.")

    api = Alpaca(key, secret)
    acct = api.account()
    say(f"Connected to PAPER account. Equity ${float(acct['equity']):,.2f}")

    if once:                                      # used by GitHub Actions
        check_once(api, symbol)
        return

    while True:
        try:
            check_once(api, symbol)
        except KeyboardInterrupt:
            raise
        except Exception as e:                    # keep running on hiccups
            say(f"Error: {e}")
        time.sleep(CHECK_EVERY_SECONDS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Paper-trading bot (fake money).")
    ap.add_argument("--simulate", action="store_true",
                    help="offline practice on random prices, no account needed")
    ap.add_argument("--seed", type=int, default=None, help="random seed for --simulate")
    ap.add_argument("--symbol", default="SPY", help="stock/ETF ticker (default SPY)")
    ap.add_argument("--once", action="store_true",
                    help="check the market once and exit (for scheduled runs)")
    args = ap.parse_args()
    try:
        if args.simulate:
            import backtest
            seed_args = [] if args.seed is None else ["--seed", str(args.seed)]
            backtest.main(["--synthetic", "--no-save"] + seed_args)
            print("\nOn random prices no strategy has a real edge: run it with a "
                  "few different --seed values and watch costs drag it down.")
        else:
            run_live(args.symbol.upper(), once=args.once)
    except KeyboardInterrupt:
        say("Stopped.")
