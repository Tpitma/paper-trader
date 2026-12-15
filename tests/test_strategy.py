import unittest

import strategy


class TestSMA(unittest.TestCase):
    def test_average_of_last_n(self):
        self.assertEqual(strategy.sma([1, 2, 3, 4, 5], 2), 4.5)

    def test_too_few_values(self):
        with self.assertRaises(ValueError):
            strategy.sma([1, 2], 3)


class TestSignal(unittest.TestCase):
    def test_not_enough_data(self):
        self.assertIsNone(strategy.signal([1.0] * 30, fast=10, slow=30))

    def test_uptrend_buys(self):
        rising = [float(i) for i in range(1, 50)]
        self.assertEqual(strategy.signal(rising, fast=10, slow=30), "buy")

    def test_downtrend_sells(self):
        falling = [float(i) for i in range(50, 1, -1)]
        self.assertEqual(strategy.signal(falling, fast=10, slow=30), "sell")

    def test_flat_gives_nothing(self):
        self.assertIsNone(strategy.signal([100.0] * 50, fast=10, slow=30))

    def test_fast_must_be_shorter(self):
        with self.assertRaises(ValueError):
            strategy.signal([1.0] * 50, fast=30, slow=10)

    def test_only_recent_window_matters(self):
        # Same last 31 prices -> same signal, whatever came before.
        tail = [float(i) for i in range(1, 32)]
        self.assertEqual(strategy.signal([999.0] * 100 + tail, 10, 30),
                         strategy.signal(tail, 10, 30))


class TestSignalSeries(unittest.TestCase):
    def test_matches_signal_bar_by_bar(self):
        import random
        rng = random.Random(0)
        price, closes = 100.0, []
        for _ in range(600):
            price *= 1 + rng.gauss(0, 0.01)
            closes.append(price)
        series = strategy.signal_series(closes, 10, 30)
        for i in range(len(closes)):
            self.assertEqual(series[i], strategy.signal(closes[:i + 1], 10, 30), i)


if __name__ == "__main__":
    unittest.main()
