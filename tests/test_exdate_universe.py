import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _fake import FakeClient, bars  # noqa: E402
from nse_mcp import exdate as E  # noqa: E402
from nse_mcp import universe as U  # noqa: E402
from nse_mcp.client import MCPError  # noqa: E402

TODAY = "2026-07-01"


def clients(actions=None, prev_close=100.0, last_close=100.0, live_error=False):
    def quote(args):
        if live_error:
            raise MCPError("502")
        return {"stock": {"symbol": args["symbol"], "preClosePrice": prev_close}}
    bhav = FakeClient({"get_corporate_actions": {"actions": actions or []},
                       "get_stock_history": {"data": bars([last_close - 1, last_close], end="2026-06-30")}})
    live = FakeClient({"cm_get_stock_quote": quote})
    return lambda server="bhavcopy": bhav if server == "bhavcopy" else live


class ExDateTests(unittest.TestCase):
    def run_check(self, **kw):
        with mock.patch.object(E, "thread_client", clients(**kw)), mock.patch.object(E, "today_ist", lambda: TODAY):
            return E.check("TEST.NS", TODAY)

    def test_clear(self):
        r = self.run_check()
        self.assertIs(r["ex_date"], False)

    def test_action_dated_today(self):
        r = self.run_check(actions=[{"exDate": TODAY, "actionType": "DIVIDEND", "purpose": "Dividend - Rs 5"}])
        self.assertIs(r["ex_date"], True)
        self.assertIn("Dividend", r["reason"])

    def test_base_price_reset(self):
        r = self.run_check(prev_close=50.0, last_close=100.0)  # 1:1 bonus: NSE halves the base price
        self.assertIs(r["ex_date"], True)
        self.assertIn("base price", r["reason"])

    def test_live_failure_is_unknown_not_an_error(self):
        r = self.run_check(live_error=True)
        self.assertIsNone(r["ex_date"])


class UniverseTests(unittest.TestCase):
    def test_etf_names(self):
        for s in ["NIFTYBEES", "GOLDBETA", "LIQUIDIETF", "HDFCGOLD", "SBISILVER", "SENSEXETF", "AONELIQUID",
                  "BANKNIFTY1", "GSEC10IETF", "SILVERCASE"]:
            self.assertTrue(U.looks_like_etf(s), s)
        for s in ["RELIANCE", "GOLDIAM", "SILVERTUC", "ITC", "M&M", "BAJAJ-AUTO", "HDFCBANK"]:
            self.assertFalse(U.looks_like_etf(s), s)

    def test_top_equities_sorts_and_filters(self):
        fake = FakeClient({"cm_get_equity_stocks": {"stocks": [
            {"symbol": "AAA", "series": "EQ", "value": 10}, {"symbol": "NIFTYBEES", "series": "EQ", "value": 99},
            {"symbol": "BBB", "series": "EQ", "value": 50}, {"symbol": "CCC", "series": "BE", "value": 70}]}})
        self.assertEqual(U.top_equities(5, client=fake), ["BBB", "AAA"])


if __name__ == "__main__":
    unittest.main()
