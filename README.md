# paper-trader

A small trading bot that trades **fake money** on an [Alpaca](https://alpaca.markets) paper account, plus the tools to test it honestly: a backtester, performance metrics and a report on the live trades.

The strategy is deliberately simple: a **moving-average crossover** on SPY (an ETF that tracks the S&P 500). The aim of the project is learning to build, run and evaluate a trading system properly, not making money. See [REPORT.md](REPORT.md) for what happened and why.

## How it works

| Part | What it does |
|---|---|
| `strategy.py` | The trading rule. Buy when the 10-bar average of 15-minute closes is above the 30-bar average, sell when it's below. Uses at most 10% of the account per trade. |
| `paper_trader.py` | The live bot. Checks the market, trades on a signal, and only ever talks to Alpaca's paper endpoint. |
| `.github/workflows/paper-trader.yml` | Runs the bot every 15 minutes during US market hours on GitHub Actions, so no computer needs to stay on. |
| `fetch_data.py` | Downloads historical price bars from Alpaca into `data/`. |
| `backtest.py` | Replays the same strategy over historical data and compares it with buy-and-hold. |
| `metrics.py` | Return, volatility, Sharpe ratio, max drawdown, win rate. |
| `live_report.py` | Pulls the bot's real paper trades from Alpaca and works out the P&L of each one. |
| `tests/` | Unit tests, run on every push by `.github/workflows/tests.yml`. |

Everything uses only the Python standard library (3.10+). `matplotlib` is optional, for charts.

## Running it

Set your **paper** API keys first:

```bash
export APCA_API_KEY_ID="your-paper-key"          # PowerShell: $env:APCA_API_KEY_ID="..."
export APCA_API_SECRET_KEY="your-paper-secret"
```

```bash
python paper_trader.py --simulate                 # quick demo on random prices, no keys needed
python paper_trader.py --symbol SPY               # run the live paper bot (Ctrl+C to stop)

python fetch_data.py --symbol SPY --timeframe 15Min --start 2020-01-01
python backtest.py data/SPY_15Min.csv             # backtest, saves results/equity_curve.csv (+ .png)
python backtest.py data/SPY_15Min.csv --by-year   # each year separately
python backtest.py data/SPY_15Min.csv --sweep     # try other FAST/SLOW lengths
python backtest.py data/SPY_15Min.csv --cost-bps 3   # pessimistic trading costs

python live_report.py --symbol SPY                # what the live bot actually did

python -m unittest discover tests                 # run the tests
```

On GitHub, the keys are stored as repository secrets named `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`.

## Backtesting honestly

The backtester is built to avoid the usual ways backtests flatter a strategy:

- **No look-ahead.** A decision made at a bar's close is filled at the *next* bar's open. A test checks that changing future prices never changes past results.
- **Trading costs.** Every fill pays `--cost-bps` (default 1 basis point = 0.01%) for spread and slippage. The report also shows the no-cost result, so you can see how much costs eat.
- **Fair benchmark.** The bot only puts 10% of the account into the market, so it's compared with holding 10% of the account in SPY, as well as with holding 100%.
- **Same code as live.** Backtest and bot both import `strategy.py`.
- **Overfitting warning.** `--sweep` picks the best parameters with hindsight, so check the winner on a period it wasn't chosen on.

## Limitations

- The free `iex` data feed only includes trades on one exchange, so bars are thinner than the whole market's.
- Paper fills are simulated by Alpaca and are kinder than real ones.
- One symbol and one simple rule: this is a learning project, not investment advice.
