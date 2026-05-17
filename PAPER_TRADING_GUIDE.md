# SPY Actual-Data Backtesting Guide

This app is focused on testing a SPY first-hour intraday strategy against actual
Alpaca historical minute bars. The frontend no longer uses a manual SPY
reference price.

## 1. Start Backend

```bash
cd /Users/saurabhpatni/IdeaProjects/trading-bot
source venv/bin/activate
cp .env.example .env
```

Then edit `.env` and add paper keys:

```bash
ALPACA_API_KEY=your_paper_api_key
ALPACA_SECRET_KEY=your_paper_secret_key
```

Start the backend:

```bash
./venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend also accepts Alpaca's alternate env names:

```bash
APCA_API_KEY_ID=your_paper_api_key
APCA_API_SECRET_KEY=your_paper_secret_key
```

API docs:

```text
http://127.0.0.1:8000/docs
```

Useful routes:

- `GET /broker/paper-account`
- `POST /backtest/orb`
- `POST /strategy/orb/signal`

## 2. Start Frontend

```bash
cd /Users/saurabhpatni/IdeaProjects/trading-bot/frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open the Vite URL, usually:

```text
http://127.0.0.1:5173/
```

If that port is busy, Vite will print another one, such as `5174`.

## 3. How To Use The Web App

1. Click `Connect paper account` to confirm Alpaca credentials work.
2. Choose the historical date range to test.
3. Keep starting capital at `$500` or change it for comparison.
4. Choose strategy, risk per trade, reward multiple, opening range minutes, and trading window.
5. Click `Run actual-data backtest`.
6. Review ending capital, monthly P/L, return, trade count, win rate, wins, losses, and each simulated trade.

## 4. Current Strategy

- Symbol: `SPY`
- Data: Alpaca one-minute historical bars
- Main strategy: disciplined combo using ORB breakout, VWAP direction, short-term momentum, and range-width filter
- Comparison strategies: ORB breakout, ORB plus VWAP trend filter, VWAP pullback, and opening range reversal
- Optimizer: tests disciplined strategy variants and returns the strongest result for the selected month
- Opening range: first configured minutes after market open
- Trading window: first configured minutes of the regular session
- Sizing: risk percent of current equity, capped by max leverage
- Exit: target, stop, or end of first-hour window
- Target: default research target is `$500` to `$1500` in one month

## 5. Important Notes

Backtest results are not a prediction. They are a way to reject bad ideas early.
With a `$500` account and `20%` risk, the first trade can risk about `$100`.
That can accelerate gains, but it can also destroy the account quickly. Use the
win rate and max drawdown fields together, not just the ending balance.
