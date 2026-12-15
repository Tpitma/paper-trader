"""
strategy.py - the trading rule, kept separate from Alpaca and scheduling.

Both the live bot (paper_trader.py) and the backtester (backtest.py) import
from here, so the strategy you backtest is exactly the one you run live.

Strategy: moving-average crossover, long only.
  - 'buy'  when the fast moving average is above the slow one (uptrend)
  - 'sell' when it is below (downtrend)
The caller only acts when the signal disagrees with what it holds, so trades
happen at crossovers, and a late or skipped run can't miss one.
"""

# Default settings (the live bot uses these; the backtester can override them)
FAST = 10                 # fast moving average length (bars)
SLOW = 30                 # slow moving average length (bars)
TIMEFRAME = "15Min"       # bar size: 1Min, 5Min, 15Min, 1Hour, 1Day
POSITION_FRACTION = 0.10  # use at most 10% of account equity per trade


def sma(values, n):
    """Simple moving average of the last n values."""
    if n <= 0:
        raise ValueError("n must be positive")
    if len(values) < n:
        raise ValueError(f"need at least {n} values, got {len(values)}")
    return sum(values[-n:]) / n


def signal(closes, fast=FAST, slow=SLOW):
    """Return 'buy', 'sell' or None from a list of closing prices
    (oldest first). Only looks at prices it is given, never ahead."""
    if fast >= slow:
        raise ValueError("fast must be shorter than slow")
    if len(closes) < slow + 1:
        return None
    fast_now, slow_now = sma(closes, fast), sma(closes, slow)
    if fast_now > slow_now:
        return "buy"
    if fast_now < slow_now:
        return "sell"
    return None


def signal_series(closes, fast=FAST, slow=SLOW):
    """signal() for every bar at once: element i equals
    signal(closes[:i + 1]). Uses running sums so long backtests stay fast."""
    if fast >= slow:
        raise ValueError("fast must be shorter than slow")
    prefix = [0.0]
    for c in closes:
        prefix.append(prefix[-1] + c)
    out = []
    for i in range(len(closes)):
        n = i + 1
        if n < slow + 1:
            out.append(None)
            continue
        fast_now = (prefix[n] - prefix[n - fast]) / fast
        slow_now = (prefix[n] - prefix[n - slow]) / slow
        out.append("buy" if fast_now > slow_now
                   else "sell" if fast_now < slow_now else None)
    return out
