# Contributing

Thanks for helping. A few ground rules keep this repo useful and safe to share.

## Scope
- In scope: data access, research, screening, education, new agents, better docs.
- Out of scope: placing orders, broker integrations, "buy/sell" signals, price targets.
- Never commit NSE data (price files, dumps, caches). Tests use synthetic data.

## Adding or changing an agent
1. Create `.claude/agents/<name>.md` with `name`, `description` (say *when* to use it), an explicit
   `tools:` list (`mcp__nse-bhavcopy__<tool>` / `mcp__cm-market__<tool>`), and `model`.
2. In the body include `## Steps`, `## Output` (a fixed format) and `## Rules` (no advice, dates on
   every number).
3. Optionally add a slash command in `.claude/skills/<command>/SKILL.md` that names the agent in bold
   (`Use the **<name>** subagent ...`) and passes `$ARGUMENTS`.
4. Run `python3 -m unittest discover -s tests`. `tests/test_agents.py` fails if an agent lists or
   mentions a tool the servers do not have.

## When NSE changes its tools
Run `python3 scripts/gen_tools_doc.py`. It refreshes `tests/fixtures/tools_*.json` and
`docs/tools.md` from the live servers. Then fix whatever `tests/test_agents.py` reports.

## Code style
Standard library only, Python 3.9+. Keep functions small and testable without the network.
