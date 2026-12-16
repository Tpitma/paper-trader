# What happened, and why

## 1. What I built

I created a bot that trades SPY which is an ETF that tracks the S&P 500 on an Alpaca account paper trading with fake money. I used Github actions to run the bot every 15 minutes during hours when the US markets are open. I made the bot use a moving-average crossover: buy and hold when the 10-bar average of 15-minute closes is above the 30 bar average and sell when it is below. Each trade used 10% of the account. 

To actually check the success of my bot I made a back tester that replays the same code over historical data from mid 2020. It fills orders at the next bar's open (so it can't see the future), charges trading costs, and compares the result with simply holding the stock over the same amount of time.

## 2. Live results (paper account)

| | Value |
|---|---|
| Period | 18 Nov 2026 to 14 Dec 2026 |
| Round trips | 11 |
| Win rate | 18% (2 of 11) |
| Total P&L | **−$469.60** |
| Holding the same 13 shares instead | **−$541.34** |

SPY fell from about $734 to $693 (−5.6%) over these weeks. The bot lost money, but **less than just holding**, because it was out of the market for some of the fall.

## 3. Backtest results

SPY, 15-minute bars, July 2020 to December 2026 (47,628 bars, 6.4 years), with a cost of 1 basis point (0.01%) per fill.

| | Total | Per year | Sharpe | Max drawdown |
|---|---|---|---|---|
| Strategy | +0.80% | +0.12% | 0.12 | −3.3% |
| Strategy, no costs | +2.64% | +0.41% | 0.37 | −2.9% |
| Buy & hold 10% (fair comparison) | +13.12% | +1.95% | 0.80 | −3.8% |
| Buy & hold 100% | +134.41% | +14.27% | 0.89 | −26.4% |

By year, the strategy lost money in 2022 (−2.55%) and 2026 (−0.14%) and made small gains in the other years, but it **never beat holding the same 10% of SPY in any year**.

## 4. Why did it lose?

- **Market direction (live).** Most of my live losses just came from the market falling. Holding would have lost even more, so the live losses don't show that the bot is broken.
- **No real edge (backtest).** Only 36% of trades won. The average win ($90.60) was bigger than the average loss ($50.36) but the wins and losses almost cancel out: the strategy made under $1 per trade on average after costs ($800 over 905 trades). That is essentially zero.
- **Too many trades.** About 140 round trips a year. Over the full period, costs came to $1,780, which took the result from +2.64% down to +0.80%. At 3 bps per fill instead of 1, the strategy loses money overall (−2.68%).
- **Whipsaw.** On 15-minute bars the averages cross constantly in sideways markets, producing many small false signals.
- **Bad parameters.** Of 16 fast/slow combinations tested, 10/30 came **last**. Slower settings that trade less did better (best: 5/200, +6.22%), but **none beat just holding the market**. I also picked the best combination with hindsight, so it would probably do worse on new data.
- **Small sample.** 11 live trades is far too few to judge anything. Over the backtest, yearly win rates ranged from 29% to 49%, so a run of 2 wins in 11 is well within normal bad luck.

## 5. What I learned

- Live results are not always representative of the success of the bot. Holding would have lost more over the same time period.
- Backtests have to fill on the next bar and include costs, or they make the strategy seem better than it is.
- Trading costs are very important to account for when making many trades, in my case they turned a small gain into a loss.
- A few weeks of results can't be used to tell between skill and luck. Lots of trades over years are needed.
- Choosing the best parameters from a sweep is a form of overfitting, so the winner has to be checked on data it wasn't chosen on.

## 6. What I'd try next

- Daily bars instead of 15-minute bars, to cut trading and costs.
- Out-of-sample testing: choose parameters on 2020–2023, then test on 2024–2026.
- A long-term trend filter (e.g. only buy when the price is above its 200-day average).
- Testing the same rule on other ETFs to see if the result holds.
