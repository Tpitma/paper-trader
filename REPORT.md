# What happened, and why

*Fill this in after running `live_report.py` and `backtest.py`. Keep it short: one page is plenty. The prompts in italics are there to guide you; replace them with your own findings.*

## 1. What I built

*Two or three sentences: a moving-average crossover bot on SPY, trading a paper account every 15 minutes through GitHub Actions, with a backtester to test the same rule on history.*

## 2. Live results (paper account)

*From `python live_report.py`.*

| | Value |
|---|---|
| Period | *e.g. 2026-11-xx to 2026-12-xx* |
| Round trips | |
| Win rate | |
| Total P&L | |
| Holding the same position instead | |

## 3. Backtest results

*From `python backtest.py data/SPY_15Min.csv --by-year`. Paste the main table.*

| | Total | Per year | Sharpe | Max DD |
|---|---|---|---|---|
| Strategy | | | | |
| Strategy, no costs | | | | |
| Buy & hold 10% | | | | |

## 4. Why did it lose?

*Check each of these and say what you found, with numbers:*

- **Market direction:** *did SPY fall over the live period, or did the bot lose while the market rose?*
- **Costs:** *how big is the gap between "Strategy" and "Strategy, no costs"? Compare costs paid with total P&L.*
- **Overtrading and whipsaw:** *how many round trips per year? Win rate and average win vs average loss: is it lots of small losses from false signals in sideways markets?*
- **Sample size:** *how many live trades? Is a few weeks enough to tell skill from luck? Compare it with the year-by-year backtest spread.*
- **Parameters:** *from `--sweep`, do nearby FAST/SLOW values give similar results (robust) or wildly different ones (fragile)?*

## 5. What I learned

*Two to four bullet points. For example: why a backtest must fill at the next bar, why benchmarks matter, why a few weeks of results mean very little.*

## 6. What I'd try next

*For example: daily bars instead of 15-minute, a trend filter, testing on other ETFs, or out-of-sample testing on a held-back period.*
