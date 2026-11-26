import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _fake import bars  # noqa: E402
from nse_mcp import history as H  # noqa: E402
from nse_mcp import screener as S  # noqa: E402


def hist(closes, volume=1000000, end="2026-06-30"):
    return {"rows": H.clean_rows(bars(closes, volume=volume, end=end)), "notes": []}


class IndicatorTests(unittest.TestCase):
    def test_rsi_extremes(self):
        self.assertEqual(S.rsi(list(range(1, 40))), 100.0)
        self.assertLess(S.rsi(list(range(40, 1, -1))), 1)
        self.assertIsNone(S.rsi([1, 2, 3]))



class SetupTests(unittest.TestCase):
    def test_breakout(self):
        closes = [100 + (i % 3) for i in range(40)] + [110]
        self.assertIn("breakout_20d", S.setups(closes)[0])

    def test_bull_flag(self):
        closes = [100] * 20 + [100 + 2 * i for i in range(1, 11)] + [120, 121, 120, 121, 120]
        self.assertIn("bull_flag", S.setups(closes)[0])

    def test_oversold(self):
        self.assertIn("oversold", S.setups(list(range(140, 99, -1)))[0])



class ScreenTests(unittest.TestCase):
    def test_filters(self):
        up = [100 + (i % 3) for i in range(40)] + [110]
        data = {
            "GOOD": hist(up),
            "THIN": hist(up, volume=10),
            "CHEAP": hist([x / 10 for x in up]),
            "STALE": hist(up, end="2026-06-29"),
            "SHORT": hist(up[-10:]),
        }
        hits, counts = S.screen(data, min_price=50, min_volume=300000)
        self.assertEqual([h["symbol"] for h in hits], ["GOOD"])
        self.assertEqual((counts["illiquid"], counts["stale"], counts["short"]), (2, 1, 1))
        self.assertEqual(counts["session"], "2026-06-30")

    def test_only(self):
        up = [100 + (i % 3) for i in range(40)] + [110]
        hits, _ = S.screen({"A": hist(up)}, only={"oversold"})
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
