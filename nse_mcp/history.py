"""Daily OHLCV from the Bhavcopy server, cleaned and adjusted for splits and bonuses.

Bhavcopy prices are raw: on a 1:1 bonus the price simply halves. A day that opens more than
GAP away from the previous close triggers one corporate-action lookup, and NSE's own
`adjustmentFactor` is applied to every earlier bar. Gaps with no split or bonus on record
(circuit moves, demergers) are left as they are and reported.
"""
import concurrent.futures

from .client import thread_client

GAP = 0.15
CHUNK_MONTHS = 3  # get_stock_history returns at most 3 months per call
FIELDS = ("open", "high", "low", "close", "volume")


def nse_symbol(sym):
    """'RELIANCE.NS' / 'reliance' -> 'RELIANCE'."""
    s = sym.strip().upper()
    return s[:-3] if s.endswith((".NS", ".BO")) else s


def clean_rows(data, series=("EQ",)):
    """Raw get_stock_history rows -> [{date, open, high, low, close, volume}] oldest first."""
    rows = []
    for r in data or []:
        if series and (r.get("series") or "EQ") not in series:
            continue
        c = r.get("close")
        if c in (None, 0):
            continue
        c = float(c)
        rows.append({"date": r["date"],
                     "open": float(r.get("open") or c), "high": float(r.get("high") or c),
                     "low": float(r.get("low") or c), "close": c, "volume": int(r.get("volume") or 0)})
    rows.sort(key=lambda r: r["date"])
    return rows


def big_gaps(rows, gap=GAP):
    return [rows[i]["date"] for i in range(1, len(rows))
            if rows[i - 1]["close"] and abs(rows[i]["open"] / rows[i - 1]["close"] - 1) > gap]


def factor(action):
    try:
        f = float(action.get("adjustmentFactor") or 1)
    except (TypeError, ValueError):
        return 1.0
    return f if f > 0 else 1.0


def adjust(rows, actions):
    """Back-adjust bars before each ex-date with a factor != 1. Returns what was applied."""
    applied = []
    for a in sorted(actions or [], key=lambda a: a.get("exDate") or ""):
        f, ex = factor(a), a.get("exDate") or ""
        if f == 1.0 or not ex:
            continue
        if not any(r["date"] < ex for r in rows) or not any(r["date"] >= ex for r in rows):
            continue
        for r in rows:
            if r["date"] < ex:
                for k in ("open", "high", "low", "close"):
                    r[k] = round(r[k] * f, 2)
                r["volume"] = int(round(r["volume"] / f))
        applied.append({"exDate": ex, "type": a.get("actionType"), "factor": f})
    return applied


def corporate_actions(sym, start, end, client=None):
    c = client or thread_client("bhavcopy")
    d = c.call("get_corporate_actions", {"symbol": nse_symbol(sym), "fromDate": start, "toDate": end})
    return (d.get("actions") or []) if isinstance(d, dict) else []


def history(sym, months=3, end_date=None, adjusted=True, client=None):
    """-> {"symbol", "rows", "notes"}. One call per 3 months (chained with next_end_date), plus one
    corporate-action lookup when a big overnight gap needs explaining."""
    c = client or thread_client("bhavcopy")
    raw, left, end = [], max(1, int(months)), end_date
    while left > 0:  # the server returns at most CHUNK_MONTHS per call and a next_end_date to chain
        args = {"symbol": nse_symbol(sym), "months": min(CHUNK_MONTHS, left)}
        if end:
            args["endDate"] = end
        d = c.call("get_stock_history", args)
        part = (d.get("data") if isinstance(d, dict) else None) or []
        raw += part
        left -= CHUNK_MONTHS
        end = d.get("next_end_date") if isinstance(d, dict) else None
        if not part or not end:
            break
    seen, rows = set(), []
    for r in clean_rows(raw):
        if r["date"] not in seen:
            seen.add(r["date"])
            rows.append(r)
    notes = []
    if adjusted and rows:
        gaps = big_gaps(rows)
        if gaps:
            applied = adjust(rows, corporate_actions(sym, rows[0]["date"], rows[-1]["date"], c))
            notes += ["adjusted %s %s x%g" % (a["exDate"], a["type"], a["factor"]) for a in applied]
            left = big_gaps(rows)
            if left:
                notes.append("unexplained gap(s) on %s (circuit move or a corporate action NSE does "
                             "not list)" % ", ".join(left))
    return {"symbol": nse_symbol(sym), "rows": rows, "notes": notes}


def history_many(symbols, months=3, workers=6, progress=None):
    """Fetch many symbols in parallel. -> (results {SYM: history()}, errors {SYM: message})."""
    out, errors = {}, {}

    def job(s):
        try:
            return s, history(s, months), None
        except Exception as e:  # one bad symbol must not stop the batch
            return s, None, str(e)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for k, (s, res, err) in enumerate(ex.map(job, symbols), 1):
            if err:
                errors[nse_symbol(s)] = err
            elif not res["rows"]:
                errors[nse_symbol(s)] = "no EQ rows"
            else:
                out[res["symbol"]] = res
            if progress and k % 50 == 0:
                progress(k, len(symbols))
    return out, errors
