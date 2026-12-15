#!/usr/bin/env python3
"""
backtest.py - run the moving-average strategy over historical prices.

Usage
-----
    python backtest.py data/SPY_15Min.csv            # one backtest
    python backtest.py data/SPY_15Min.csv --by-year  # each calendar year separately
    python backtest.py data/SPY_15Min.csv --sweep    # try many FAST/SLOW pairs
    python backtest.py --synthetic                   # random prices, no data needed

Get the CSV with fetch_data.py first. The CSV needs the columns
time, open, high, low, close (volume is optional).

How the simulation avoids cheating
----------------------------------
* The signal at a bar only uses closes up to and including that bar.
* The order is filled at the NEXT bar's open, because in real life you only
  know a bar's close once it has finished. Filling at the same close you
  used to decide is the classic look-ahead bug in backtests.
* Every fill pays a cost (spread + slippage), set with --cost-bps.
* Shares are whole numbers and position size follows the live bot
  (POSITION_FRACTION of equity), so results are comparable to live trading.
"""

import argparse
import csv
import os
import random
import sys
from datetime import datetime, timedelta, timezone

import metrics
import strategy

START_CASH = 100_000.0   # Alpaca paper accounts start with $100k


# ----------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------
def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def load_bars(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit(f"{path} has no rows")
    bars = []
    for r in rows:
        bars.append({
            "time": parse_time(r["time"]),
            "open": float(r["open"]),
            "high": float(r.get("high") or r["close"]),
            "low": float(r.get("low") or r["close"]),
            "close": float(r["close"]),
        })
    bars.sort(key=lambda b: b["time"])
    return bars


def synthetic_bars(n=5000, seed=None, timeframe_minutes=15):
    """Random-walk prices with a small upward drift. No real edge exists in
    these, so any strategy 'profit' here is luck."""
    rng = random.Random(seed)
    per_day = int(390 // timeframe_minutes)        # 6.5-hour US trading day
    day = datetime(2022, 1, 3, 14, 30, tzinfo=timezone.utc)
    price, bars = 100.0, []
    while len(bars) < n:
        if day.weekday() < 5:                      # skip weekends
            for k in range(per_day):
                if len(bars) == n:
                    break
                open_ = price
                price *= 1 + rng.gauss(0.00002, 0.002)
                bars.append({"time": day + timedelta(minutes=k * timeframe_minutes),
                             "open": open_, "high": max(open_, price),
                             "low": min(open_, price), "close": price})
        day += timedelta(days=1)
    return bars


def span_years(bars):
    days = (bars[-1]["time"] - bars[0]["time"]).total_seconds() / 86400
    return max(days / 365.25, 1e-9)


# ----------------------------------------------------------------------
# Simulation
# ----------------------------------------------------------------------
def run_backtest(bars, fast=strategy.FAST, slow=strategy.SLOW,
                 fraction=strategy.POSITION_FRACTION, cost_bps=1.0,
                 start_cash=START_CASH):
    """Simulate the strategy. Returns a dict with the equity curve, the
    completed round trips and some bookkeeping."""
    cost = cost_bps / 10_000
    closes = [b["close"] for b in bars]
    cash, shares = start_cash, 0
    entry = None
    pending = None
    equity, round_trips = [], []
    costs_paid, bars_in_market, orders = 0.0, 0, 0

    for i, bar in enumerate(bars):
        # 1) Fill yesterday's decision at this bar's open.
        if pending == "buy" and shares == 0:
            fill = bar["open"] * (1 + cost)
            qty = int(cash * fraction // fill)
            if qty > 0:
                cash -= qty * fill
                costs_paid += qty * bar["open"] * cost
                shares, orders = qty, orders + 1
                entry = {"time": bar["time"], "price": fill, "qty": qty}
        elif pending == "sell" and shares > 0:
            fill = bar["open"] * (1 - cost)
            cash += shares * fill
            costs_paid += shares * bar["open"] * cost
            orders += 1
            round_trips.append({
                "entry_time": entry["time"], "exit_time": bar["time"],
                "qty": shares, "entry_price": entry["price"],
                "exit_price": fill, "pnl": shares * (fill - entry["price"]),
            })
            shares, entry = 0, None
        pending = None

        # 2) Value the account at this bar's close.
        equity.append(cash + shares * bar["close"])
        if shares:
            bars_in_market += 1

        # 3) Decide using only prices we have seen so far.
        window = closes[max(0, i - slow): i + 1]
        s = strategy.signal(window, fast, slow)
        if (s == "buy" and shares == 0) or (s == "sell" and shares > 0):
            pending = s

    return {
        "equity": equity,
        "round_trips": round_trips,
        "open_position": entry,
        "costs_paid": costs_paid,
        "orders": orders,
        "exposure": bars_in_market / len(bars),
    }


def buy_and_hold(bars, fraction=1.0, cost_bps=1.0, start_cash=START_CASH):
    """Buy once at the first bar's open and hold to the end."""
    fill = bars[0]["open"] * (1 + cost_bps / 10_000)
    qty = int(start_cash * fraction // fill)
    cash = start_cash - qty * fill
    return [cash + qty * b["close"] for b in bars]


# ----------------------------------------------------------------------
# Reporting
# ----------------------------------------------------------------------
def evaluate(bars, fast, slow, fraction, cost_bps):
    years = span_years(bars)
    bpy = len(bars) / years
    res = run_backtest(bars, fast, slow, fraction, cost_bps)
    gross = run_backtest(bars, fast, slow, fraction, 0.0)
    rows = {
        "Strategy": metrics.summary(res["equity"], years, bpy),
        "Strategy, no costs": metrics.summary(gross["equity"], years, bpy),
        f"Buy & hold {fraction:.0%}": metrics.summary(
            buy_and_hold(bars, fraction, cost_bps), years, bpy),
        "Buy & hold 100%": metrics.summary(
            buy_and_hold(bars, 1.0, cost_bps), years, bpy),
    }
    return res, rows, years


def pct(x):
    return f"{x:+.2%}"


def print_table(rows):
    print(f"  {'':24}{'Total':>10}{'Per year':>10}{'Vol':>9}"
          f"{'Sharpe':>8}{'Max DD':>9}")
    for name, m in rows.items():
        print(f"  {name:24}{pct(m['total_return']):>10}"
              f"{pct(m['annualised_return']):>10}"
              f"{m['annualised_volatility']:>8.1%} {m['sharpe']:>7.2f}"
              f"{m['max_drawdown']:>9.1%}")


def report(bars, args, label=""):
    res, rows, years = evaluate(bars, args.fast, args.slow,
                                args.fraction, args.cost_bps)
    ts = metrics.trade_stats(res["round_trips"])
    print(f"\n{label}{bars[0]['time']:%Y-%m-%d} to {bars[-1]['time']:%Y-%m-%d}"
          f"  ({len(bars):,} bars, {years:.2f} years)")
    print(f"  FAST={args.fast} SLOW={args.slow} position={args.fraction:.0%}"
          f" cost={args.cost_bps} bps per fill\n")
    print_table(rows)
    print(f"\n  Round trips: {ts['round_trips']}  "
          f"(about {ts['round_trips'] / years:.0f} per year)")
    if ts["round_trips"]:
        print(f"  Win rate: {ts['win_rate']:.0%}   avg win ${ts['avg_win']:,.2f}"
              f"   avg loss ${ts['avg_loss']:,.2f}")
    print(f"  Time in the market: {res['exposure']:.0%}")
    print(f"  Costs paid: ${res['costs_paid']:,.2f}")
    if res["open_position"]:
        print("  (A position was still open at the end; it is valued at the "
              "last close but not counted as a round trip.)")
    return res


def sweep(bars, args):
    fasts = [5, 10, 20, 50]
    slows = [20, 30, 50, 100, 200]
    years = span_years(bars)
    bpy = len(bars) / years
    results = []
    for f in fasts:
        for s in slows:
            if f >= s:
                continue
            r = run_backtest(bars, f, s, args.fraction, args.cost_bps)
            m = metrics.summary(r["equity"], years, bpy)
            results.append((f, s, m, len(r["round_trips"])))
    results.sort(key=lambda x: x[2]["sharpe"], reverse=True)
    bh = metrics.summary(buy_and_hold(bars, args.fraction, args.cost_bps),
                         years, bpy)
    print(f"\nParameter sweep ({len(results)} combinations, "
          f"cost={args.cost_bps} bps, position={args.fraction:.0%})")
    print(f"  Benchmark: buy & hold {args.fraction:.0%} -> "
          f"total {pct(bh['total_return'])}, Sharpe {bh['sharpe']:.2f}\n")
    print(f"  {'FAST':>5}{'SLOW':>6}{'Total':>10}{'Sharpe':>8}"
          f"{'Max DD':>9}{'Trips':>7}")
    for f, s, m, n in results:
        print(f"  {f:>5}{s:>6}{pct(m['total_return']):>10}{m['sharpe']:>8.2f}"
              f"{m['max_drawdown']:>9.1%}{n:>7}")
    print("\n  Careful: the best row here is chosen with hindsight. Check it "
          "on a period you did NOT sweep on before believing it.")


def save_equity(bars, res, args, path="results/equity_curve.csv"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bench = buy_and_hold(bars, args.fraction, args.cost_bps)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "strategy", f"buy_hold_{args.fraction:.0%}"])
        for b, e, h in zip(bars, res["equity"], bench):
            w.writerow([b["time"].isoformat(), f"{e:.2f}", f"{h:.2f}"])
    print(f"\n  Equity curve saved to {path}")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  (pip install matplotlib to also get a chart)")
        return
    times = [b["time"] for b in bars]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(times, res["equity"], label="Strategy")
    ax.plot(times, bench, label=f"Buy & hold {args.fraction:.0%}")
    ax.set_title(f"MA crossover {args.fast}/{args.slow} vs buy & hold")
    ax.set_ylabel("Account value ($)")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    png = path.replace(".csv", ".png")
    fig.savefig(png, dpi=120)
    print(f"  Chart saved to {png}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Backtest the MA crossover strategy.")
    ap.add_argument("csv", nargs="?", help="bars CSV from fetch_data.py")
    ap.add_argument("--synthetic", action="store_true",
                    help="use random prices instead of a CSV")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--fast", type=int, default=strategy.FAST)
    ap.add_argument("--slow", type=int, default=strategy.SLOW)
    ap.add_argument("--fraction", type=float, default=strategy.POSITION_FRACTION,
                    help="share of equity per trade (default matches live bot)")
    ap.add_argument("--cost-bps", type=float, default=1.0,
                    help="cost per fill in basis points (1 bp = 0.01%%)")
    ap.add_argument("--by-year", action="store_true",
                    help="also report each calendar year separately")
    ap.add_argument("--sweep", action="store_true",
                    help="try a grid of FAST/SLOW values")
    ap.add_argument("--no-save", action="store_true",
                    help="don't write results/equity_curve.csv")
    args = ap.parse_args(argv)

    if args.synthetic:
        bars = synthetic_bars(seed=args.seed)
    elif args.csv:
        bars = load_bars(args.csv)
    else:
        ap.error("give a CSV file or --synthetic")
    if len(bars) < args.slow + 2:
        sys.exit("Not enough bars for the chosen SLOW length.")

    if args.sweep:
        sweep(bars, args)
        return
    res = report(bars, args)
    if args.by_year:
        years = sorted({b["time"].year for b in bars})
        for y in years:
            sub = [b for b in bars if b["time"].year == y]
            if len(sub) > args.slow + 2:
                report(sub, args, label=f"[{y}] ")
    if not args.no_save:
        save_equity(bars, res, args)


if __name__ == "__main__":
    main()
