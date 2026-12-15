import unittest
from datetime import datetime, timedelta, timezone

import backtest


def make_bars(closes, gap_open=None):
    """Bars where each open equals the previous close, unless gap_open maps
    a bar index to a different open price."""
    t = datetime(2024, 1, 2, 14, 30, tzinfo=timezone.utc)
    bars, prev = [], closes[0]
    for i, c in enumerate(closes):
        o = (gap_open or {}).get(i, prev)
        bars.append({"time": t + timedelta(minutes=15 * i), "open": o,
                     "high": max(o, c), "low": min(o, c), "close": c})
        prev = c
    return bars


class TestBacktest(unittest.TestCase):
    def test_flat_prices_never_trade(self):
        res = backtest.run_backtest(make_bars([100.0] * 100), 10, 30, 1.0, 1.0)
        self.assertEqual(res["orders"], 0)
        self.assertEqual(res["equity"][-1], backtest.START_CASH)

    def test_fills_at_next_open_not_same_close(self):
        # Uptrend: the first 'buy' signal appears at the close of bar 30.
        # Give bar 31 a very different open; the entry must use that price.
        closes = [100 + i for i in range(60)]
        bars = make_bars(closes, gap_open={31: 500.0})
        res = backtest.run_backtest(bars, 10, 30, 1.0, 0.0)
        self.assertEqual(res["open_position"]["price"], 500.0)
        self.assertEqual(res["open_position"]["time"], bars[31]["time"])

    def test_future_prices_dont_change_past_decisions(self):
        # Look-ahead check: changing prices after bar k must not change
        # the equity curve up to bar k.
        base = [100 + (i % 17) - (i % 5) * 0.7 for i in range(300)]
        changed = base[:200] + [x * 3 for x in base[200:]]
        a = backtest.run_backtest(make_bars(base), 5, 20, 1.0, 1.0)
        b = backtest.run_backtest(make_bars(changed), 5, 20, 1.0, 1.0)
        self.assertEqual(a["equity"][:200], b["equity"][:200])

    def test_costs_reduce_returns(self):
        bars = backtest.synthetic_bars(n=3000, seed=1)
        free = backtest.run_backtest(bars, 10, 30, 1.0, 0.0)
        paid = backtest.run_backtest(bars, 10, 30, 1.0, 5.0)
        self.assertGreater(paid["orders"], 0)
        self.assertLess(paid["equity"][-1], free["equity"][-1])
        self.assertGreater(paid["costs_paid"], 0)

    def test_position_fraction_respected(self):
        closes = [100 + i for i in range(60)]
        res = backtest.run_backtest(make_bars(closes), 10, 30, 0.10, 0.0)
        pos = res["open_position"]
        self.assertLessEqual(pos["qty"] * pos["price"], 0.10 * backtest.START_CASH)

    def test_round_trip_pnl(self):
        # Up then down: one buy, one sell; P&L = qty * (exit - entry).
        closes = [100 + i for i in range(50)] + [149 - 2 * i for i in range(50)]
        res = backtest.run_backtest(make_bars(closes), 5, 20, 1.0, 0.0)
        self.assertGreaterEqual(len(res["round_trips"]), 1)
        t = res["round_trips"][0]
        self.assertAlmostEqual(t["pnl"], t["qty"] * (t["exit_price"] - t["entry_price"]))

    def test_buy_and_hold(self):
        bars = make_bars([100.0, 110.0, 120.0])
        eq = backtest.buy_and_hold(bars, 1.0, 0.0)
        self.assertAlmostEqual(eq[-1], backtest.START_CASH * 1.2)


if __name__ == "__main__":
    unittest.main()
