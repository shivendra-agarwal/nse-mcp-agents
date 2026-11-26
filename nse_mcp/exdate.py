"""Does a stock go ex (dividend, split, bonus, rights) on a given day?

Two signals:
  1. A corporate action dated that day, from the Bhavcopy server. In our tests the server
     listed an action only once it had happened, so this is often empty on the day itself.
  2. On an ex-date NSE resets the stock's base price. If the live quote's previous close
     differs from the last official Bhavcopy close by more than BASE_DRIFT, NSE has
     adjusted it, which is a strong hint that the stock went ex today. Only meaningful when
     `day` is today.

Failures never raise: the result says the check was incomplete.
"""
import datetime

from .client import MCPError, thread_client
from .history import clean_rows, nse_symbol

BASE_DRIFT = 0.005
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def today_ist():
    return datetime.datetime.now(IST).date().isoformat()


def check(sym, day=None):
    """-> {"symbol", "day", "ex_date": True/False/None, "reason", "signals": {...}}.
    ex_date None means the check could not be completed."""
    s, day = nse_symbol(sym), day or today_ist()
    out = {"symbol": s, "day": day, "ex_date": False, "reason": "no ex-date found", "signals": {}}
    bhav = thread_client("bhavcopy")
    try:
        d = bhav.call("get_corporate_actions", {"symbol": s, "fromDate": day, "toDate": day})
        acts = [a for a in (d.get("actions") or []) if a.get("exDate") == day] if isinstance(d, dict) else []
        out["signals"]["actions"] = acts
        if acts:
            out.update(ex_date=True, reason="corporate action dated %s: %s" % (
                day, "; ".join(a.get("purpose") or a.get("actionType", "?") for a in acts)))
            return out
    except MCPError as e:
        out["signals"]["actions_error"] = str(e)[:200]
    if day != today_ist():
        out["reason"] += " (the base-price check only works for today)"
        if "actions_error" in out["signals"]:
            out.update(ex_date=None, reason="check incomplete: " + out["signals"]["actions_error"])
        return out
    try:
        h = bhav.call("get_stock_history", {"symbol": s, "months": 1})
        prior = [r for r in clean_rows(h.get("data") if isinstance(h, dict) else None) if r["date"] < day]
        q = thread_client("live").call("cm_get_stock_quote", {"symbol": s})
        pre = float(((q or {}).get("stock") or {}).get("preClosePrice") or 0)
    except (MCPError, TypeError, ValueError, AttributeError) as e:
        out.update(ex_date=None, reason="check incomplete: %s" % str(e)[:200])
        return out
    if not prior or not pre:
        out.update(ex_date=None, reason="check incomplete: no official close or no live previous close")
        return out
    official = prior[-1]["close"]
    out["signals"].update(official_close=official, official_date=prior[-1]["date"], live_prev_close=pre)
    if abs(pre / official - 1) > BASE_DRIFT:
        out.update(ex_date=True, reason="NSE's previous close today is %.2f, the official close on %s "
                   "was %.2f: NSE adjusted the base price, likely an ex-date" % (pre, prior[-1]["date"], official))
    return out
