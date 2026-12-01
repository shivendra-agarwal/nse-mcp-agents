# nse-mcp-agents

This repo gives Claude Code six agents and a small Python toolkit over NSE's two public MCP
servers (`.mcp.json`: `nse-bhavcopy` for end-of-day data, `cm-market` for delayed live snapshots).

## Rules for every answer
- Information and education only. Never give buy/sell/hold calls, price targets, position sizes or forecasts.
- Report NSE's numbers as returned, with the date (and for live data, the timestamp). Never estimate a missing value.
- Live data is delayed (about 1–3 minutes). There are no intraday candles in these servers.
- Bhavcopy prices are NOT adjusted for splits and bonuses; use `python3 -m nse_mcp history SYMBOL` for adjusted data.
- `deliveryQty` is always 0 in Bhavcopy rows; don't report delivery percentages.
- Dates are IST. NSE trades 09:15–15:30 IST, Monday to Friday, except exchange holidays.

## Which agent
- market-pulse: the whole market on a day · stock-researcher: one or a few stocks
- eod-screener: scan many stocks for setups · corporate-actions-watch: dividends/splits/bonus, ex-date today
- sector-rotation: indices and sectors · live-watch: delayed live quotes

## Code
- `nse_mcp/` is standard-library Python 3.9+. Run tests with `python3 -m unittest discover -s tests`.
- Regenerate `docs/tools.md` and the tool fixtures with `python3 scripts/gen_tools_doc.py` when NSE changes its tools.
