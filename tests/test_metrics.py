import math
import unittest

import metrics


class TestMetrics(unittest.TestCase):
    def test_total_return(self):
        self.assertAlmostEqual(metrics.total_return([100, 110, 121]), 0.21)

    def test_annualised_return_two_years(self):
        self.assertAlmostEqual(metrics.annualised_return([100, 121], 2), 0.10)

    def test_max_drawdown(self):
        # Peak 120, trough 90 -> -25%
        self.assertAlmostEqual(metrics.max_drawdown([100, 120, 90, 110, 130]), -0.25)

    def test_no_drawdown_when_always_rising(self):
        self.assertEqual(metrics.max_drawdown([1, 2, 3]), 0.0)

    def test_sharpe_zero_when_flat(self):
        self.assertEqual(metrics.sharpe_ratio([100] * 10, 252), 0.0)

    def test_sharpe_sign(self):
        up = [100 * (1.01 if i % 2 else 1.002) ** i for i in range(50)]
        self.assertGreater(metrics.sharpe_ratio(up, 252), 0)

    def test_trade_stats(self):
        s = metrics.trade_stats([{"pnl": 10}, {"pnl": -5}, {"pnl": 20}, {"pnl": -15}])
        self.assertEqual(s["round_trips"], 4)
        self.assertAlmostEqual(s["win_rate"], 0.5)
        self.assertAlmostEqual(s["avg_win"], 15)
        self.assertAlmostEqual(s["avg_loss"], -10)

    def test_trade_stats_empty(self):
        self.assertTrue(math.isnan(metrics.trade_stats([])["win_rate"]))


if __name__ == "__main__":
    unittest.main()
