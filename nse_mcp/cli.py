"""Command line: python3 -m nse_mcp <command> ...

  tools    [bhavcopy|live] [--json]        list a server's tools
  call     SERVER TOOL ['{"arg": ...}']    call any tool, print the JSON
  history  SYMBOL [--months 3] [--raw] [--csv]
                                           daily OHLCV, split/bonus adjusted unless --raw
  universe [--top 200] [--include-etfs]    most traded EQ stocks right now (live server)
  screen   [--top 200 | --symbols A,B | --file F] [--setup breakout_20d,...]
           [--min-price 50] [--min-volume 300000] [--months 3] [--json]
                                           end-of-day setup screen on adjusted closes
  exdate   SYMBOL [--day YYYY-MM-DD]       does the stock go ex today?

Unofficial; not affiliated with NSE. Information and education only, not investment advice.
"""
import argparse
import csv
import json
import sys
import time

from . import exdate, history, screener, universe
from .client import Client, MCPError

NOTE = "A screen is a list of charts that match a rule, not a list of stocks to buy. Not investment advice."


def _print_json(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def cmd_tools(a):
    tools = Client(a.server).tools()
    if a.json:
        _print_json(tools)
        return 0
    for t in tools:
        props = (t.get("inputSchema") or {}).get("properties", {})
        first = ((t.get("description") or "").strip().splitlines() or [""])[0]
        print("%s(%s)\n    %s" % (t["name"], ", ".join(props), first[:150]))
    return 0


def cmd_call(a):
    args = json.loads(a.args) if a.args else {}
    out = Client(a.server).call(a.tool, args)
    print(out if isinstance(out, str) else json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_history(a):
    h = history.history(a.symbol, a.months, adjusted=not a.raw)
    if a.csv:
        w = csv.writer(sys.stdout)
        w.writerow(("date",) + history.FIELDS)
        for r in h["rows"]:
            w.writerow([r["date"]] + [r[k] for k in history.FIELDS])
    else:
        _print_json(h)
    for n in h["notes"]:
        print("note: " + n, file=sys.stderr)
    return 0 if h["rows"] else 1


def cmd_universe(a):
    for s in universe.top_equities(a.top, a.include_etfs):
        print(s)
    return 0


def _symbols(a):
    if a.symbols:
        return [history.nse_symbol(s) for s in a.symbols.replace(" ", ",").split(",") if s.strip()]
    if a.file:
        return universe.from_file(a.file)
    return universe.top_equities(a.top, a.include_etfs)


def cmd_screen(a):
    t0 = time.time()
    syms = _symbols(a)
    log = (lambda k, n: print("  fetched %d of %d" % (k, n), file=sys.stderr)) if not a.quiet else None
    hist, errors = history.history_many(syms, a.months, a.workers, log)
    only = set(a.setup.split(",")) if a.setup else None
    bad = (only or set()) - set(screener.SETUPS)
    if bad:
        raise SystemExit("unknown setup(s): %s (choose from %s)" % (", ".join(sorted(bad)), ", ".join(screener.SETUPS)))
    hits, counts = screener.screen(hist, a.min_price, a.min_volume, only)
    counts.update(requested=len(syms), failed=len(errors), seconds=round(time.time() - t0, 1))
    if a.json:
        _print_json({"counts": counts, "hits": hits, "errors": errors, "note": NOTE})
        return 0 if hits else 1
    print("NSE Bhavcopy screen, session %s: %d of %d symbols fetched, %d scanned (%d illiquid, "
          "%d short, %d stale), %.0fs." % (counts["session"], len(hist), len(syms), counts["scanned"],
                                           counts["illiquid"], counts["short"], counts["stale"], counts["seconds"]))
    if errors:
        print("Failed: " + ", ".join(sorted(errors)[:10]) + (" ..." if len(errors) > 10 else ""))
    if not hits:
        print("No setups.")
    else:
        print("%-14s %10s %8s %6s  %s" % ("symbol", "close", "₹ cr", "RSI", "setups"))
        for h in hits[:a.show]:
            print("%-14s %10.2f %8.1f %6s  %s" % (h["symbol"], h["close"], h["turnover_cr"],
                                                  "-" if h["rsi"] is None else "%.1f" % h["rsi"],
                                                  ", ".join(screener.SETUPS[t] for t in h["setups"])))
        if len(hits) > a.show:
            print("... and %d more (--show N or --json)." % (len(hits) - a.show))
    for sym, h in sorted(hist.items()):
        for n in h["notes"]:
            print("note %s: %s" % (sym, n))
    print(NOTE)
    return 0 if hits else 1


def cmd_exdate(a):
    r = exdate.check(a.symbol, a.day)
    if a.json:
        _print_json(r)
    else:
        flag = {True: "EX-DATE", False: "clear", None: "UNKNOWN"}[r["ex_date"]]
        print("%s %s: %s. %s" % (r["symbol"], r["day"], flag, r["reason"]))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m nse_mcp", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("tools", help="list a server's tools")
    s.add_argument("server", nargs="?", default="bhavcopy", choices=["bhavcopy", "live"])
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_tools)

    s = sub.add_parser("call", help="call any tool")
    s.add_argument("server")
    s.add_argument("tool")
    s.add_argument("args", nargs="?", help="JSON object of arguments")
    s.set_defaults(fn=cmd_call)

    s = sub.add_parser("history", help="daily OHLCV for one symbol")
    s.add_argument("symbol")
    s.add_argument("--months", type=int, default=3)
    s.add_argument("--raw", action="store_true", help="skip the split/bonus adjustment")
    s.add_argument("--csv", action="store_true")
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("universe", help="most traded EQ symbols")
    s.add_argument("--top", type=int, default=200)
    s.add_argument("--include-etfs", action="store_true")
    s.set_defaults(fn=cmd_universe)

    s = sub.add_parser("screen", help="end-of-day setup screen")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--top", type=int, default=200, help="screen the N most traded EQ stocks (max 500)")
    g.add_argument("--symbols", help="comma-separated symbols")
    g.add_argument("--file", help="one symbol per line")
    s.add_argument("--include-etfs", action="store_true", help="keep ETFs in a --top universe")
    s.add_argument("--setup", help="only these setups: " + ",".join(screener.SETUPS))
    s.add_argument("--months", type=int, default=3)
    s.add_argument("--min-price", type=float, default=50.0)
    s.add_argument("--min-volume", type=int, default=300000)
    s.add_argument("--workers", type=int, default=6)
    s.add_argument("--show", type=int, default=25)
    s.add_argument("--json", action="store_true")
    s.add_argument("--quiet", action="store_true")
    s.set_defaults(fn=cmd_screen)

    s = sub.add_parser("exdate", help="ex-date check for today")
    s.add_argument("symbol")
    s.add_argument("--day")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_exdate)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except MCPError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
