"""
metrics.py - performance statistics for an equity curve and a list of trades.

All functions use only the standard library. Returns are simple (not log)
returns, the risk-free rate is taken as 0, and annualisation uses the number
of bars per year, which the backtester works out from the data's dates.
"""

import math


def returns(equity):
    """Bar-by-bar simple returns from an equity curve."""
    return [equity[i] / equity[i - 1] - 1 for i in range(1, len(equity))]


def total_return(equity):
    return equity[-1] / equity[0] - 1


def annualised_return(equity, years):
    """Compound annual growth rate (CAGR)."""
    if years <= 0:
        return float("nan")
    return (equity[-1] / equity[0]) ** (1 / years) - 1


def annualised_volatility(equity, bars_per_year):
    r = returns(equity)
    if len(r) < 2:
        return 0.0
    mean = sum(r) / len(r)
    var = sum((x - mean) ** 2 for x in r) / (len(r) - 1)
    return math.sqrt(var) * math.sqrt(bars_per_year)


def sharpe_ratio(equity, bars_per_year):
    """Annualised Sharpe ratio with a 0% risk-free rate.
    Returns 0 when there is no variation (e.g. the strategy never traded)."""
    r = returns(equity)
    if len(r) < 2:
        return 0.0
    mean = sum(r) / len(r)
    var = sum((x - mean) ** 2 for x in r) / (len(r) - 1)
    if var == 0:
        return 0.0
    return mean / math.sqrt(var) * math.sqrt(bars_per_year)


def max_drawdown(equity):
    """Largest peak-to-trough fall, as a negative fraction (e.g. -0.12)."""
    peak, worst = equity[0], 0.0
    for v in equity:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def trade_stats(round_trips):
    """round_trips: list of dicts with a 'pnl' key (one per buy->sell)."""
    n = len(round_trips)
    wins = [t["pnl"] for t in round_trips if t["pnl"] > 0]
    losses = [t["pnl"] for t in round_trips if t["pnl"] <= 0]
    return {
        "round_trips": n,
        "win_rate": len(wins) / n if n else float("nan"),
        "avg_win": sum(wins) / len(wins) if wins else 0.0,
        "avg_loss": sum(losses) / len(losses) if losses else 0.0,
    }


def summary(equity, years, bars_per_year):
    return {
        "total_return": total_return(equity),
        "annualised_return": annualised_return(equity, years),
        "annualised_volatility": annualised_volatility(equity, bars_per_year),
        "sharpe": sharpe_ratio(equity, bars_per_year),
        "max_drawdown": max_drawdown(equity),
    }
