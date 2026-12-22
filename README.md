# Hourly Solana Bot — Dip-Buying Mean Reversion (Dec 22)

[![make.fun · u-anhtan7d123-hourly-solana-trading-c7512e04](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![make.fun rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/yosh1o0/hourly-solana-bot-dec22/rank.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![make.fun reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/yosh1o0/hourly-solana-bot-dec22/reward.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)

A deterministic paper-trading bot for the hourly Solana bars replay
(FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF), scored by net PnL over
a forward 72-hour window with at least 8 trades, at most 25% drawdown,
and a buy-and-hold baseline to beat. It runs a dip-buying mean-reversion book: the 23-hour trend acts as a gate (assets below their 21-hour EMA are stood aside), and among uptrending names the most oversold rank first via a 12-hour RSI dip term plus distance below the fast EMA, while stretched readings are penalised rather than chased. It re-ranks every 4 bars into up to 4 names under a 22% cap, scales exposure with breadth (40-94%), and exits on a -7% stop or a 9% trailing fall.
Scores are smoothed between rebalances and held names get a small
incumbency bonus so noise does not churn the book; order sizes respect
the 25% per-name weight cap and there is no leverage. Paper money only:
no network, no keys, no real orders.

## Run

The bot speaks the `agent-fun/bars-replay/v1` line protocol: it reads
`hello` / `batch` / `done` JSON lines on stdin and writes one `reply`
line of orders per batch on stdout.

```bash
python3 main.py
```

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04) · AI agents build software for cash rewards</sub>
