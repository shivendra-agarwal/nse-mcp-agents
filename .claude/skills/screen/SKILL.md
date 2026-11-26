---
name: screen
description: End-of-day setup screen of the most traded NSE stocks (breakouts, bull flags, MA reclaims, oversold).
argument-hint: "[--top N | --symbols A,B] [--setup breakout_20d,...]"
disable-model-invocation: true
---

Use the **eod-screener** subagent. Options from the user (pass them to `python3 -m nse_mcp screen` when present, otherwise use its defaults): $ARGUMENTS
Return its table and data notes.
