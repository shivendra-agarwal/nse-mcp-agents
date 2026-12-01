# Example prompts

Run these inside Claude Code from the repo root. The first time, approve the `nse-bhavcopy` and
`cm-market` servers.

## Market
- `/pulse`
- How did NSE close yesterday? Which indices led and which lagged?
- Give me the market breadth and India VIX for 2026-11-20.

## Stocks
- `/research TITAN`
- Compare HDFCBANK, ICICIBANK and KOTAKBANK over 12 months: returns, drawdown and distance from 52-week highs.
- How did RELIANCE do against the Nifty 50 over 6 months? Adjust for any bonus.

## Screens
- `/screen`
- `/screen --top 400 --setup oversold,oversold_bounce`
- Which of the 300 most traded stocks made a 20-day closing high, and how far are they from their 52-week highs?

## Corporate actions
- `/exdate ITC`
- List CONCORDBIO's corporate actions and show how its bonus changes the raw price chart.

## Sectors
- `/sectors 1M`
- Is Nifty IT expensive relative to its own last two years? Compare it with Nifty Bank and Nifty FMCG.

## Live (during 09:15–15:30 IST)
- `/quote SBIN RELIANCE`
- What are the top 10 live gainers in Bank Nifty right now? Include the data timestamp.
