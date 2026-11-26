---
name: pulse
description: NSE market brief for today or a given date (breadth, VIX, movers, most traded, index rotation).
argument-hint: "[YYYY-MM-DD]"
disable-model-invocation: true
---

Use the **market-pulse** subagent to write the NSE market brief for: $ARGUMENTS
(If no date was given, use the latest session; during market hours include the delayed live view.)
Return its brief as it is.
