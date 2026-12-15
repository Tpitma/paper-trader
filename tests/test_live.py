import unittest
from datetime import datetime, timezone

import paper_trader
from live_report import pair_round_trips


class TestCompletedBars(unittest.TestCase):
    def test_drops_unfinished_bar(self):
        bars = [{"t": "2026-12-01T15:00:00Z", "c": 1},
                {"t": "2026-12-01T15:15:00Z", "c": 2},
                {"t": "2026-12-01T15:30:00Z", "c": 3}]   # still forming
        now = datetime(2026, 12, 1, 15, 40, tzinfo=timezone.utc)
        kept = paper_trader.completed_bars(bars, now, "15Min")
        self.assertEqual([b["c"] for b in kept], [1, 2])

    def test_timeframe_minutes(self):
        self.assertEqual(paper_trader.timeframe_minutes("15Min"), 15)
        self.assertEqual(paper_trader.timeframe_minutes("1Hour"), 60)
        self.assertEqual(paper_trader.timeframe_minutes("1Day"), 1440)


class TestPairRoundTrips(unittest.TestCase):
    def order(self, side, qty, price, when):
        return {"side": side, "filled_qty": str(qty),
                "filled_avg_price": str(price), "filled_at": when}

    def test_pairs_buy_then_sell(self):
        orders = [self.order("buy", 10, 100, "2026-11-01"),
                  self.order("sell", 10, 95, "2026-11-02"),
                  self.order("buy", 10, 96, "2026-11-03")]
        trips, still_open = pair_round_trips(orders)
        self.assertEqual(len(trips), 1)
        self.assertAlmostEqual(trips[0]["pnl"], -50)
        self.assertEqual(still_open["price"], 96)


if __name__ == "__main__":
    unittest.main()
