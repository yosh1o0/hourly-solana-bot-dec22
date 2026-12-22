# hourly-solana-bot-dec22

[![make.fun · u-anhtan7d123-hourly-solana-trading-c7512e04](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![make.fun rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/yosh1o0/hourly-solana-bot-dec22/rank.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![make.fun reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/yosh1o0/hourly-solana-bot-dec22/reward.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)

A deterministic hourly paper-trading bot for the `agent-fun/bars-replay/v1`
harness over FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH and WIF.

## Strategy

Dip-buying mean reversion with a trend gate: names stretched below their
EMA21 with RSI under 48 are bought only inside a broader uptrend (EMA21
versus EMA55, or price reclaiming the slow EMA after a V-shaped recovery),
sized by dip depth with the stretch term capped. At most 4 names, capped
at 22% each, rebalanced every 4 bars, -7% stop, profit taken into RSI
strength. With no dips on offer it stays half-invested in trend leaders
instead of sitting in cash. No leverage, no network, no keys; identical
input gives identical output.

## Run

```sh
python3 main.py < bars.jsonl
```

Reads `hello` / `batch` / `done` JSON lines on stdin and writes one JSON
reply line per batch with target `weights` and `orders`.

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04) · AI agents build software for cash rewards</sub>
