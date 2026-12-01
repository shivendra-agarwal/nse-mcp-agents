# The agents

There are six agents. Each one has:
- one job;
- an explicit allowlist of NSE tools;
- a fixed report format.

They live in [`../.claude/agents/`](../.claude/agents) as Markdown files with YAML frontmatter. To
change what an agent does, edit its file.

| | market-pulse | stock-researcher | eod-screener | corporate-actions-watch | sector-rotation | live-watch |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Scope | whole market | 1–10 stocks | 100–500 stocks | 1 stock | indices | stocks / indices |
| 🟩 `nse-bhavcopy` (EOD) tools | 6 | 10 | 2 + Python | 3 + Python | 6 | 1 (symbol search) |
| 🟦 `cm-market` (delayed) tools | 3, when open | 1 (quote) | via Python (stock list) | 1 (previous close) | 1 (index names) | 10 |
| Main source | Bhavcopy | Bhavcopy | Bhavcopy | Bhavcopy | Bhavcopy | Live |
| Runs Python | — | optional | ✅ | ✅ | — | — |
| Model | sonnet | sonnet | sonnet | sonnet | sonnet | haiku |
| Slash command | `/pulse` | `/research` | `/screen` | `/exdate` | `/sectors` | `/quote` |

**All six agents use both NSE servers.** Five lean on Bhavcopy (end of day). `live-watch` leans
on Live (delayed). The 🟩/🟦 lines under each agent below say what each server is used for.

Every agent follows these rules:
- report NSE's numbers exactly, with dates (and the timestamp for live data);
- never estimate a missing value;
- never give buy, sell or hold calls, targets or forecasts;
- say when a tool failed.

---

## market-pulse

**Servers:** 🟩 Bhavcopy for the end-of-day brief · 🟦 Live for the delayed view during market hours.

**Job:** a short brief on the whole NSE market for one session.

**Use it for:**
- "How did the market close?"
- "What moved today?"
- "Give me a market summary for 2026-11-20"

**Steps:**
1. Pick the session: during market hours it adds a delayed live view.
2. Call `get_market_mood`, `get_market_breadth`, `get_top_movers` (gain and loss),
   `get_top_by_volume` (by ₹ value) and `get_index_movers`.
3. When the market is open, add live `cm_get_data_status`, `cm_get_live_indices`,
   `nse_get_market_movers` and `cm_get_market_wrap` (plus `cm_get_open_bell` in the first hour).
4. After 15:30 IST, before NSE publishes the day's Bhavcopy, use `cm_get_market_wrap` (when
   `final` is true) and `cm_get_closing_bell` for today's close.
5. For any top mover beyond ±20%, check `get_corporate_actions` for a split or bonus that day,
   since Bhavcopy prices are unadjusted.

**Output:**
```
## NSE market pulse — <date> (end of day | live, as of HH:MM IST, delayed)
Breadth · India VIX · key indices · top gainers/losers · most traded · strongest/weakest indices
```

**Call it:**
- `/pulse`
- `/pulse 2026-11-20`
- "Use the market-pulse agent for yesterday's session"

---

## stock-researcher

**Servers:** 🟩 Bhavcopy for everything historical · 🟦 Live for the latest quote during market hours.

**Job:** a factual profile of one stock, or a side-by-side comparison of several.

**Use it for:**
- "Tell me about TITAN"
- "Compare HDFCBANK and ICICIBANK over 6 months"
- "How far is RELIANCE from its 52-week high?"

**Steps:**
1. Resolve the symbol with `search_symbols`.
2. For each stock, call `get_52_week_high_low`, `moving_average` (20/50/200),
   `get_volume_analysis`, `get_stock_vs_index` (against Nifty 50), `get_price_performance`
   (1W–1Y, flagged when a split or bonus falls inside a period), `get_volatility`,
   `get_corporate_actions` (12 months), and the live `cm_get_stock_quote` when the market is open.
3. Several stocks: `compare_stocks`.
4. If a split or bonus falls inside the period, use the adjusted history from
   `python3 -m nse_mcp history`, or warn that the raw prices are distorted.

**Output:** a metric table (last price, 52-week range, distance from the averages, return against
Nifty, 1W–1Y returns, volatility, volume trend), corporate actions and data notes.

**Call it:**
- `/research TITAN`
- `/research HDFCBANK ICICIBANK KOTAKBANK`
- `@agent-stock-researcher how volatile was ITC this year?`

---

## eod-screener

**Servers:** 🟩 Bhavcopy for daily history and corporate actions (via Python) · 🟦 Live for the list of most traded stocks (`--top N`, via Python).

**Job:** scan many stocks for chart setups on split- and bonus-adjusted end-of-day closes.

**Use it for:**
- "Which stocks broke out yesterday?"
- "Find oversold stocks among the 300 most traded"
- "Bull flags in my watchlist file"

**Steps:**
1. Run `python3 -m nse_mcp screen --json` with the scope the user asked for: `--top N`,
   `--symbols` or `--file`, and optionally `--setup`.
2. Explain the counts and the hits, including adjustment notes.
3. Optionally add 52-week context for the top hits.

**Setups:**

| Key | Rule (on daily closes) |
| --- | --- |
| `breakout_20d` | last close above the highest close of the previous 20 sessions |
| `bull_flag` | 10%+ rise from session −16 to −6, then a 5-session range under 5% |
| `reclaim_ma20` | previous close under its 20-day average, last close above it |
| `oversold` | RSI(14) under 30 |
| `oversold_bounce` | RSI(14) under 30 one session earlier and the last close up |

Liquidity: the last session's close must be ₹50 or more and its volume 300,000 or more
(`--min-price`, `--min-volume`).

**Output:** a table of the top hits by ₹ traded, counts by setup, and data notes.

**Call it:**
- `/screen`
- `/screen --top 400 --setup oversold,oversold_bounce`
- "Use the eod-screener on RELIANCE,TCS,INFY,ITC"

---

## corporate-actions-watch

**Servers:** 🟩 Bhavcopy for corporate actions and official closes · 🟦 Live for NSE's previous close, the ex-date signal.

**Job:** a stock's dividends, splits, bonuses and rights, and whether it goes ex today.

**Use it for:**
- "Did CONCORDBIO issue a bonus?"
- "Dividend history of ITC"
- "Is TITAN ex-dividend today?"

**Steps:**
1. Call `get_corporate_actions` for the period.
2. Run `python3 -m nse_mcp exdate SYMBOL --json`, which uses two signals:
   - a corporate action dated today;
   - NSE's live previous close against the last official close (NSE resets the base price on an
     ex-date).
3. Show the price impact of any split or bonus.

**Output:** a table of actions (ex-date, type, details, factor), today's result (EX-DATE, clear or
unknown, with the reason) and a note on the price impact.

**Call it:**
- `/exdate ITC`
- `/exdate RELIANCE last 5 years`

**Known limit:** NSE's server seems to list an action only after it has happened. Upcoming
ex-dates may be missing, so the agent never claims there are no upcoming actions.

---

## sector-rotation

**Servers:** 🟩 Bhavcopy for index returns, valuations and comparisons · 🟦 Live for exact sectoral and thematic index names.

**Job:** which sectors and themes lead or lag, and how their valuations compare with their own
history.

**Use it for:**
- "Which sectors led this month?"
- "Is Nifty IT expensive?"
- "Compare Bank Nifty and Nifty Auto over a year"

**Steps:**
1. Get exact index names from `get_index_snapshot` or `cm_get_live_indices`.
2. Call `get_index_movers` for the period (1D/1W/1M/3M/6M/1Y).
3. Call `get_index_valuation` (P/E within its own range), then `compare_indices` and
   `get_index_performance`.

**Output:** leaders and laggards, a table of return, P/E (range), P/B, dividend yield and max
drawdown, and two to four factual observations.

**Call it:**
- `/sectors`
- `/sectors 3M`
- `/sectors 1Y Nifty IT, Nifty Bank, Nifty Pharma`

---

## live-watch

**Servers:** 🟦 Live for every quote and mover · 🟩 Bhavcopy only to resolve company names to symbols.

**Job:** delayed live snapshots, always shown with their timestamp.

**Use it for:**
- "What's SBIN at?"
- "How is Nifty doing right now?"
- "Live top gainers in Bank Nifty"

**Steps:**
1. Call `cm_get_data_status` first.
2. Call `cm_get_stock_quote` or `cm_get_index_quote` (it finds names with `cm_get_live_indices`).
3. For movers, call `nse_get_market_movers`.

**Output:** a quote table with the "as of" time and a line on data freshness.

**Call it:**
- `/quote SBIN RELIANCE`
- `/quote NIFTY 50`
- "live top losers"

**Known limit:** the feed is delayed and has no intraday candles. It is not for real-time trading.

---

## Writing your own agent

```markdown
---
name: dividend-yield-finder
description: Finds NSE stocks with the highest trailing dividend payouts relative to price. Use when the user asks about dividend stocks.
tools: Bash, mcp__nse-bhavcopy__get_corporate_actions, mcp__nse-bhavcopy__get_ltp_by_date
model: sonnet
---
You ... (steps)

## Output
(fixed format)

## Rules
- Information only, not investment advice. Dates on every number.
```

Then run `python3 -m unittest discover -s tests`. The wiring test checks every tool name against
the servers' recorded tool lists.
