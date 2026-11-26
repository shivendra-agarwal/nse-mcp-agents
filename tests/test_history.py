import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _fake import FakeClient, bars  # noqa: E402
from nse_mcp import history as H  # noqa: E402


class HistoryTests(unittest.TestCase):

    def test_clean_rows_keeps_eq_and_sorts(self):
        rows = bars([10, 11, 12]) + bars([5], series="BE")
        out = H.clean_rows(list(reversed(rows)))
        self.assertEqual([r["close"] for r in out], [10, 11, 12])

    def test_bonus_is_back_adjusted(self):
        # 1:1 bonus on day 3: the raw price halves overnight
        raw = bars([200, 202, 204, 102, 103], gap_open={3: 101})
        ex = raw[3]["date"]
        fake = FakeClient({
            "get_stock_history": {"data": raw},
            "get_corporate_actions": {"actions": [{"exDate": ex, "actionType": "BONUS", "adjustmentFactor": 0.5}]},
        })
        h = H.history("TEST", 1, client=fake)
        self.assertEqual([r["close"] for r in h["rows"]], [100, 101, 102, 102, 103])
        self.assertEqual(h["rows"][0]["volume"], 2000000)
        self.assertIn("BONUS", h["notes"][0])
        self.assertEqual(H.big_gaps(h["rows"]), [])

    def test_unexplained_gap_is_reported_not_adjusted(self):
        raw = bars([100, 100, 80, 81], gap_open={2: 80})
        fake = FakeClient({"get_stock_history": {"data": raw}, "get_corporate_actions": {"actions": []}})
        h = H.history("TEST", 1, client=fake)
        self.assertEqual(h["rows"][0]["close"], 100)
        self.assertIn("unexplained", h["notes"][-1])

    def test_no_gap_no_extra_call(self):
        fake = FakeClient({"get_stock_history": {"data": bars([100, 101, 102])}})
        H.history("TEST", 1, client=fake)
        self.assertEqual([c[0] for c in fake.calls], ["get_stock_history"])

    def test_long_history_is_chained(self):
        older, newer = bars([90, 91, 92], end="2026-03-31"), bars([100, 101, 102], end="2026-06-30")
        pages = [{"data": newer, "next_end_date": "2026-03-31"}, {"data": older, "next_end_date": "2025-12-31"}]
        fake = FakeClient({"get_stock_history": lambda args: pages.pop(0)})
        h = H.history("TEST", 6, client=fake)
        self.assertEqual([r["close"] for r in h["rows"]], [90, 91, 92, 100, 101, 102])
        self.assertEqual(fake.calls[1][1]["endDate"], "2026-03-31")
        self.assertEqual(fake.calls[0][1]["months"], 3)

    def test_dividend_factor_one_is_ignored(self):
        rows = H.clean_rows(bars([100, 101, 102]))
        self.assertEqual(H.adjust(rows, [{"exDate": rows[1]["date"], "adjustmentFactor": 1.0}]), [])


if __name__ == "__main__":
    unittest.main()
