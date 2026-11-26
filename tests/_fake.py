"""Synthetic data and a fake MCP client for offline tests (no NSE data is stored in the repo)."""
import datetime


def trading_days(n, end="2026-06-30"):
    d = datetime.date.fromisoformat(end)
    out = []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= datetime.timedelta(days=1)
    return out[::-1]


def bars(closes, volume=1000000, series="EQ", end="2026-06-30", gap_open=None):
    """Raw get_stock_history rows. gap_open={index: open} overrides an open."""
    days = trading_days(len(closes), end)
    rows = []
    for i, (d, c) in enumerate(zip(days, closes)):
        o = (gap_open or {}).get(i, closes[i - 1] if i else c)
        rows.append({"symbol": "TEST", "series": series, "date": d, "open": o, "high": max(o, c) * 1.01,
                     "low": min(o, c) * 0.99, "close": c, "ltp": c, "prevClose": closes[i - 1] if i else c,
                     "volume": volume, "deliveryQty": 0})
    return rows


class FakeClient:
    """Answers tool calls from a dict {tool_name: response or callable(args)}."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def call(self, name, args=None):
        self.calls.append((name, args))
        a = self.answers[name]
        return a(args) if callable(a) else a
