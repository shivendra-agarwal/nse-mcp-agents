#!/usr/bin/env python3
"""Use the toolkit as a library: market breadth, a stock's adjusted history, an ex-date check."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nse_mcp import Client  # noqa: E402
from nse_mcp import exdate, history  # noqa: E402

bhav = Client("bhavcopy")
b = bhav.call("get_market_breadth", {"date": "today"})
print("Breadth %s: %s up, %s down" % (b["date"], b["advances"], b["declines"]))

h = history.history("RELIANCE", months=6)
first, last = h["rows"][0], h["rows"][-1]
print("RELIANCE %s -> %s: %.2f -> %.2f (%+.1f%%)" % (
    first["date"], last["date"], first["close"], last["close"], (last["close"] / first["close"] - 1) * 100))
for n in h["notes"]:
    print("note:", n)

r = exdate.check("ITC")
print("ITC ex-date today:", r["ex_date"], "-", r["reason"])
