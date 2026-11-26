"""Which symbols to screen.

`top_equities(n)` asks the live server for its EQUITY list (up to 500 rows) and keeps the
EQ series, most traded value first, without ETFs (by name; see ETF_LIKE). Before the open the list reflects the previous session.
A text file with one symbol per line (or SYMBOL|Name) works too.
"""
import re

from .client import thread_client
from .history import nse_symbol

MAX_LIVE = 500
# ETFs trade in the EQ series too. NSE has no ETF flag in these tools, so this is a best-effort
# filter on the usual fund naming (NIFTYBEES, GOLDBETA, LIQUIDIETF, HDFCGOLD, ...).
ETF_LIKE = re.compile(r"(BEES|ETF|IETF|CASE|BETA|GOLD|SILVER)$|NIFTY|SENSEX|LIQUID|^GSEC")


def looks_like_etf(sym):
    return bool(ETF_LIKE.search(sym.upper()))


def top_equities(n=200, include_etfs=False, client=None):
    c = client or thread_client("live")
    d = c.call("cm_get_equity_stocks", {"limit": MAX_LIVE, "symbolFilter": ""})
    stocks = (d.get("stocks") or []) if isinstance(d, dict) else []
    eq = [s for s in stocks if (s.get("series") or "EQ") == "EQ" and s.get("symbol")
          and (include_etfs or not looks_like_etf(s["symbol"]))]
    eq.sort(key=lambda s: -float(s.get("value") or 0))
    out = []
    for s in eq:
        if s["symbol"] not in out:
            out.append(s["symbol"])
    return out[:n]


def from_file(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            s = line.split("|", 1)[0].split(",", 1)[0].strip()
            if s and not s.startswith("#") and s.upper() != "SYMBOL":
                s = nse_symbol(s)
                if s not in out:
                    out.append(s)
    return out
