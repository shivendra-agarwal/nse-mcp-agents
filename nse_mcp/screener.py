"""End-of-day setup screener on daily closes.

Setups (all on adjusted daily closes, oldest first, 30+ sessions):
  breakout_20d     the last close is above the highest close of the 20 sessions before it
  bull_flag        a 10%+ run (sessions -16 to -6) followed by a tight 5-session range (< 5%)
  reclaim_ma20     yesterday's close under its 20-day average, the last close above it
  oversold         RSI(14) under 30
  oversold_bounce  RSI(14) was under 30 one session ago and the last close is up

A screen is a list of charts that match a rule, not a list of stocks to buy.
"""

MIN_BARS = 30
SETUPS = {
    "breakout_20d": "20-day closing-high breakout",
    "bull_flag": "bull flag",
    "reclaim_ma20": "reclaimed the 20-day average",
    "oversold": "oversold (RSI under 30)",
    "oversold_bounce": "oversold bounce",
}


def sma(values, n):
    return sum(values[-n:]) / float(n) if len(values) >= n else None


def rsi(closes, n=14):
    """Wilder's RSI of the last close."""
    if len(closes) < n + 1:
        return None
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / n, losses / n
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
    if al == 0:
        return 100.0
    return 100 - 100 / (1 + ag / al)


def setups(closes):
    """-> (list of setup keys, numbers). Needs MIN_BARS closes."""
    c = closes
    if len(c) < MIN_BARS:
        return [], {}
    last = c[-1]
    hi20 = max(c[-21:-1])
    ma20, ma20_prev = sma(c, 20), sma(c[:-1], 20)
    run = c[-6] / c[-16] - 1
    rng5 = (max(c[-5:]) - min(c[-5:])) / last
    r, r_prev = rsi(c), rsi(c[:-1])
    tags = []
    if last > hi20:
        tags.append("breakout_20d")
    if run > 0.10 and rng5 < 0.05:
        tags.append("bull_flag")
    if c[-2] < ma20_prev and last > ma20:
        tags.append("reclaim_ma20")
    if r is not None and r < 30:
        tags.append("oversold")
    if r_prev is not None and r_prev < 30 and last > c[-2]:
        tags.append("oversold_bounce")
    return tags, {"rsi": r, "high20": hi20, "ma20": ma20, "run_pct": run * 100, "range5_pct": rng5 * 100}


def screen(histories, min_price=50.0, min_volume=300000, only=None):
    """histories = {SYM: {"rows": [...]}} -> (hits sorted by turnover, counts).
    Liquidity uses the last full session's close and volume."""
    hits = []
    counts = {"symbols": len(histories), "illiquid": 0, "short": 0, "stale": 0, "scanned": 0}
    last_dates = [h["rows"][-1]["date"] for h in histories.values() if h.get("rows")]
    latest = max(last_dates) if last_dates else None
    for sym, h in sorted(histories.items()):
        rows = h.get("rows") or []
        if not rows:
            continue
        if rows[-1]["date"] != latest:  # suspended or moved out of EQ: not comparable today
            counts["stale"] += 1
            continue
        last = rows[-1]
        if last["close"] < min_price or last["volume"] < min_volume:
            counts["illiquid"] += 1
            continue
        closes = [r["close"] for r in rows]
        if len(closes) < MIN_BARS:
            counts["short"] += 1
            continue
        counts["scanned"] += 1
        tags, nums = setups(closes)
        if only:
            tags = [t for t in tags if t in only]
        if tags:
            hits.append({"symbol": sym, "close": round(last["close"], 2), "volume": last["volume"],
                         "turnover_cr": round(last["close"] * last["volume"] / 1e7, 2),
                         "rsi": round(nums["rsi"], 1) if nums.get("rsi") is not None else None,
                         "setups": tags, "date": last["date"], "notes": h.get("notes") or []})
    hits.sort(key=lambda x: -x["turnover_cr"])
    counts["hits"] = len(hits)
    counts["session"] = latest
    return hits, counts
