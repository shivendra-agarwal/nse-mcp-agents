<p align="center">
  <img src="docs/img/hero.svg" alt="nse-mcp-agents: six Claude Code agents and a zero-dependency Python toolkit for NSE's public MCP servers" width="100%">
</p>

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue">
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776ab">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-2ea44f">
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude%20Code-agents-d97757">
  <img alt="Unofficial" src="https://img.shields.io/badge/NSE-unofficial-lightgrey">
</p>

The National Stock Exchange of India publishes two free MCP servers (Model Context Protocol): one
for **end-of-day Bhavcopy data** and one for **delayed live market snapshots**. You don't need an
API key or a login.

This repo makes them useful in two ways:

- **Six Claude Code agents.** Each one has a clear job, a fixed list of NSE tools it may call, and
  a fixed report format. You can run each one from a slash command such as `/pulse`, `/research`
  or `/screen`.
- **A small Python toolkit (`nse_mcp`).** It needs only the standard library. It fetches data from
  both servers, adjusts prices for splits and bonuses, screens hundreds of stocks for chart setups,
  and checks for ex-dates. It works with or without Claude.

> [!IMPORTANT]
> This is an **unofficial** project, not affiliated with or endorsed by NSE. NSE describes the data as
> information and education only, not investment advice, and its live feed as **not for real-time
> trading**. Nothing here places orders or recommends trades. Read [DISCLAIMER.md](DISCLAIMER.md) and
> NSE's own terms at [nseindia.com/nse-mcp](https://www.nseindia.com/nse-mcp) before you use the data.

---

## Contents

- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [The agents](#the-agents)
- [How to call an agent](#how-to-call-an-agent)
- [Python toolkit](#python-toolkit)
- [Things to know about the data](#things-to-know-about-the-data)
- [Using the servers in other clients](#using-the-servers-in-other-clients)
- [Project layout](#project-layout) · [Tests](#tests) · [Contributing](#contributing) · [License](#license)

---

## Quick start

### With Claude Code

```bash
git clone https://github.com/shivendra-agarwal/nse-mcp-agents.git
cd nse-mcp-agents
claude
```

1. Claude Code reads [`.mcp.json`](.mcp.json) and asks you to approve two project servers,
   `nse-bhavcopy` and `cm-market`. Approve both. To check them later, run `claude mcp list`.
2. Try a command:

```text
/pulse
/research TITAN
/screen --top 200 --setup breakout_20d
/exdate ITC
/sectors 1M
/quote SBIN RELIANCE
```

You can also just ask a question, for example *"Which Nifty sectors led this month, and are any of
them expensive?"* Claude hands it to the right agent.

### Without Claude (Python 3.9+, nothing to install)

```bash
python3 -m nse_mcp tools bhavcopy                       # what the server offers
python3 -m nse_mcp history CONCORDBIO --months 3 --csv  # adjusted daily OHLCV
python3 -m nse_mcp screen --top 200                     # end-of-day setup screen
python3 -m nse_mcp exdate ITC                           # does it go ex today?
python3 -m nse_mcp call live cm_get_stock_quote '{"symbol": "SBIN"}'
```

To get an `nse-mcp` command on your PATH, run `pip install .` (optional).

---

## How it works

<p align="center"><img src="docs/img/architecture.svg" alt="You ask Claude Code; a slash command or your question routes to one of six agents; the agents call NSE's two MCP servers, and two of them also run the Python toolkit" width="100%"></p>

- **Claude Code** loads the two servers from `.mcp.json`. Inside Claude Code, every NSE tool is
  named `mcp__<server>__<tool>`, for example `mcp__nse-bhavcopy__get_market_breadth`.
- **Each agent** in [`.claude/agents/`](.claude/agents) lists the exact NSE tools it may call, which
  keeps it focused and makes its behaviour predictable. Three of them (eod-screener,
  stock-researcher and corporate-actions-watch) also get `Bash`, so they can run the Python toolkit.
- **Two agents also run Python.** Calling 200+ stocks one tool call at a time is slow, so the
  screener and the ex-date check use [`nse_mcp/`](nse_mcp) through Bash. That code talks to the
  same servers, in parallel.

---

## The agents

<p align="center"><img src="docs/img/which-agent.svg" alt="Which agent to use for which question" width="100%"></p>

### Does every agent use both NSE servers?

**Yes.** All six agents use both servers, but each leans on one:

- **Five agents mainly use 🟩 `nse-bhavcopy`.** End-of-day data is complete and official. Four of
  them use 🟦 `cm-market` for a delayed live view, a quote or exact index names. The eod-screener
  uses it through Python, to pick the stocks to scan.
- **`live-watch` mainly uses 🟦 `cm-market`.** It uses Bhavcopy only to look up symbols.

<p align="center"><img src="docs/img/server-usage.svg" alt="Tools each agent may call on nse-bhavcopy and cm-market; every agent uses both" width="100%"></p>

| Agent | What it answers | Slash command | 🟩 `nse-bhavcopy` tools (end of day) | 🟦 `cm-market` tools (delayed) | Model |
| --- | --- | --- | --- | --- | --- |
| **[market-pulse](.claude/agents/market-pulse.md)** | The whole market on one day: breadth, mood and India VIX, top gainers and losers, most traded stocks, leading and lagging indices | `/pulse [date]` | **7:** `get_market_mood`, `get_market_breadth`, `get_top_movers`, `get_top_by_volume`, `get_index_movers`, `get_index_snapshot`, `get_corporate_actions` (to explain moves beyond ±20%) | **6:** `nse_get_market_movers`, `cm_get_live_indices`, `cm_get_data_status`, `cm_get_market_wrap`, `cm_get_closing_bell`, `cm_get_open_bell`. Used during market hours, and for today's close before Bhavcopy has it | sonnet |
| **[stock-researcher](.claude/agents/stock-researcher.md)** | One to ten stocks: 52-week range, 20/50/200-day averages, 1W–1Y returns, volatility, volume trend, return against Nifty, corporate actions, side-by-side comparison | `/research SYMBOL …` | **12:** `search_symbols`, `nse_lookup_symbol`, `get_stock_history`, `get_52_week_high_low`, `moving_average`, `get_volume_analysis`, `get_stock_vs_index`, `compare_stocks`, `get_corporate_actions`, `get_ltp_by_date`, `get_price_performance`, `get_volatility` | **1:** `cm_get_stock_quote`, for the latest quote during market hours | sonnet |
| **[eod-screener](.claude/agents/eod-screener.md)** | Which stocks show a setup on end-of-day data: 20-day breakout, bull flag, 20-day-average reclaim, oversold, oversold bounce | `/screen [options]` | **2 direct:** `get_top_by_volume`, `get_52_week_high_low`. **Via Python:** `get_stock_history`, `get_corporate_actions` | **Via Python:** `cm_get_equity_stocks`, to pick the most traded stocks for `--top N` | sonnet |
| **[corporate-actions-watch](.claude/agents/corporate-actions-watch.md)** | Dividends, splits, bonuses and rights for a stock, how they distort raw prices, and whether it goes ex today | `/exdate SYMBOL` | **3:** `get_corporate_actions`, `get_stock_history`, `search_symbols` (the Python ex-date check also uses them) | **1:** `cm_get_stock_quote`. NSE's live previous close is the ex-date signal | sonnet |
| **[sector-rotation](.claude/agents/sector-rotation.md)** | Leading and lagging sectoral and thematic indices over 1D to 1Y, P/E, P/B and dividend yield against their own history, index comparisons | `/sectors [period]` | **6:** `get_index_movers`, `get_index_performance`, `get_index_valuation`, `compare_indices`, `get_index_history`, `get_index_snapshot` | **1:** `cm_get_live_indices`, to find exact index names | sonnet |
| **[live-watch](.claude/agents/live-watch.md)** | Delayed live quotes for stocks and indices, live gainers and losers, SME stocks, data freshness | `/quote SYMBOL …` | **1:** `search_symbols`, to resolve company names | **10:** `cm_get_data_status`, `cm_get_allstocks_status`, `cm_get_stock_quote`, `cm_get_index_quote`, `cm_get_live_indices`, `nse_get_market_movers`, `nse_get_gainers`, `nse_get_losers`, `cm_get_equity_stocks`, `cm_get_sme_stocks` | haiku |

Every agent follows the same rules:
- it reports NSE's numbers with their dates, and gives the timestamp for live data;
- it never estimates a missing value;
- it never gives buy, sell or hold calls, price targets or forecasts.

[docs/agents.md](docs/agents.md) has each agent's full specification, with example prompts and
example output shapes.

```mermaid
flowchart LR
  subgraph B["🟩 nse-bhavcopy · end of day"]
    b1[breadth · mood · movers]
    b2[stock history · 52w · SMA · volume]
    b3[corporate actions]
    b4[index movers · valuation · compare]
    b5[symbol search]
  end
  subgraph L["🟦 cm-market · delayed"]
    l1[stock / index quotes]
    l2[live movers · live indices]
    l3[data freshness]
    l4[equity list]
  end
  MP[market-pulse] --> b1 & b4 & l2 & l3
  SR[stock-researcher] --> b2 & b3 & b5 & l1
  ES[eod-screener] --> b1 & b2
  ES -.->|Python: history + adjustment| b3
  ES -.->|Python: most traded stocks| l4
  CA[corporate-actions-watch] --> b3 & b5 & l1
  ROT[sector-rotation] --> b4 & l2
  LW[live-watch] --> l1 & l2 & l3 & l4 & b5
```

---

## How to call an agent

| Way | Example | When to use it |
| --- | --- | --- |
| Slash command | `/research HDFCBANK ICICIBANK` | Quickest. Each command in [`.claude/skills/`](.claude/skills) hands the arguments to one agent |
| Plain English | *"Is ITC ex-dividend today?"* | Claude picks the agent from the agents' descriptions |
| Name the agent | *"Use the sector-rotation agent to compare Nifty IT and Nifty Bank over 6 months"* | When you want a particular agent |
| @-mention | `@agent-eod-screener oversold stocks among the top 300` | Same as naming it, with autocomplete |
| Whole session | `claude --agent market-pulse` | Run a session as a single agent |

You can change an agent by editing its Markdown file:
- add or remove tools in `tools:`;
- switch `model:`;
- rewrite its steps or its output format.

`tests/test_agents.py` checks that every tool an agent lists, or mentions in its prompt, really
exists on NSE's servers.

---

## Python toolkit

| Command | What it does |
| --- | --- |
| `python3 -m nse_mcp tools [bhavcopy\|live] [--json]` | Lists a server's tools and their arguments |
| `python3 -m nse_mcp call SERVER TOOL '{json}'` | Calls any tool and prints the JSON |
| `python3 -m nse_mcp history SYMBOL [--months 3] [--raw] [--csv]` | Daily OHLCV, adjusted for splits and bonuses unless you pass `--raw` |
| `python3 -m nse_mcp universe [--top 200] [--include-etfs]` | The most traded EQ stocks, from the live server |
| `python3 -m nse_mcp screen [--top N \| --symbols A,B \| --file F] [--setup …] [--json]` | End-of-day setup screen |
| `python3 -m nse_mcp exdate SYMBOL [--json]` | Checks whether the stock goes ex today |

<p align="center"><img src="docs/img/screener-pipeline.svg" alt="The screen: universe, parallel history, split/bonus adjustment, liquidity filter, setup rules, ranked hits" width="100%"></p>

You can also use it as a library:

```python
from nse_mcp import Client
from nse_mcp.history import history

bhav = Client("bhavcopy")
print(bhav.call("get_market_breadth", {"date": "today"}))

h = history("RELIANCE", months=6)          # split/bonus-adjusted rows, oldest first
print(h["rows"][-1], h["notes"])
```

[examples/](examples) has example prompts and a runnable version of this snippet (`library_quickstart.py`).

---

## Things to know about the data

These are what we found while building and testing against the live servers, as of November 2026.

| Topic | What to expect | What this repo does |
| --- | --- | --- |
| Split and bonus prices | Bhavcopy prices are **raw**. On a 1:1 bonus the price simply halves | Detects overnight gaps above 15%, looks up NSE's `adjustmentFactor`, back-adjusts earlier bars and notes it |
| Unexplained gaps | Circuit moves and demergers also gap | Leaves them unadjusted and reports them as notes |
| Intraday data | **None.** No 1- or 5-minute candles, live or historical | Live tools are snapshots only, and the agents say so |
| Live delay | Snapshots trail the market by about 1–3 minutes, sometimes more | Agents always print the data timestamp |
| Ex-dates | Corporate actions seem to appear only **after** the ex-date | `exdate` also compares NSE's live previous close with the last official close, because NSE resets the base price on an ex-date |
| `deliveryQty` | Always 0 in Bhavcopy rows | Agents don't report delivery percentages |
| Reliability | Occasional HTTP 502s, about 1 second per call | Retries with back-off. The screen uses 6 threads (`--workers`) |
| Universe | No index-membership tool. The live equity list caps at 500 rows, and ETFs are in the EQ series | Ranks by traded value and filters ETFs by name (best effort, `--include-etfs` to keep them) |
| Hostname | Some pages mention `msc.nseindia.in`. In our tests only `mcp.nseindia.in` answered | `.mcp.json` uses `mcp.nseindia.in` |

---

## Using the servers in other clients

The servers are plain Streamable HTTP MCP endpoints, so any MCP client can use them:

| Server | URL |
| --- | --- |
| Bhavcopy (end of day, 25 tools) | `https://mcp.nseindia.in/bhavcopy/cm/mcp` |
| CM Market Live (delayed, 18 tools) | `https://mcp.nseindia.in/cmmkt/mcp` |

Claude Code, global rather than per project:

```bash
claude mcp add --transport http nse-bhavcopy https://mcp.nseindia.in/bhavcopy/cm/mcp
claude mcp add --transport http cm-market https://mcp.nseindia.in/cmmkt/mcp
```

[docs/tools.md](docs/tools.md) has every tool with its arguments. It is generated from the servers
themselves by `scripts/gen_tools_doc.py`.

---

## Project layout

```text
.mcp.json                  the two NSE servers for Claude Code
CLAUDE.md                  house rules Claude follows in this repo
.claude/agents/*.md        the six agents (what they do, tools, output format)
.claude/skills/*/SKILL.md  /pulse /research /screen /exdate /sectors /quote
nse_mcp/                   Python toolkit, standard library only
  client.py                MCP client: JSON-RPC over Streamable HTTP, gzip, retries
  history.py               daily OHLCV + split/bonus adjustment
  screener.py              setup rules, RSI, liquidity filter
  exdate.py                ex-date check
  universe.py              most-traded EQ stocks, ETF filter
  cli.py                   python3 -m nse_mcp …
scripts/gen_tools_doc.py   refresh docs/tools.md + test fixtures from the live servers
docs/                      agents.md, tools.md, images
examples/                  example prompts + a library quickstart
tests/                     offline unit tests on synthetic data
```

## Tests

```bash
python3 -m unittest discover -s tests              # offline, no network, ~0.1 s
```

CI runs the offline tests on Python 3.9 to 3.13. The repo contains no downloaded NSE price data.
The offline tests use synthetic bars, plus the servers' tool lists, which contain no prices.

## Contributing

Issues and pull requests are welcome, especially:
- new agents, each with a narrow job and a fixed list of tools;
- better ETF detection;
- more screener setups.

Please keep these limits:
- no order placement;
- no investment advice;
- no committed NSE data.

If NSE changes its tools, run `python3 scripts/gen_tools_doc.py` and fix any agent that
`tests/test_agents.py` flags. More in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). The screener's setup definitions follow those of
[day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill), which is also MIT licensed.
See [NOTICE](NOTICE).

The data belongs to NSE and is subject to NSE's terms. This repo only provides code to request it.
