#!/usr/bin/env python3
"""Dip-buying mean-reversion hourly paper bot (agent-fun/bars-replay/v1).

Reads JSON lines on stdin (hello / batch / done) and writes one JSON reply
line per batch on stdout carrying target weights and target orders.
Paper trading only: no network, no keys, deterministic.
"""
import json
import sys

ASSETS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
CAP = 0.22            # single-name cap (guardrail: 25%)
MAX_NAMES = 4
REBALANCE_EVERY = 4   # bars
STOP = -0.07          # a dip that keeps falling is not a dip
RSI_BUY = 48.0        # oversold-ish entry zone
RSI_SELL = 72.0       # take profit into strength


def bar_close(bar):
    for k in ("c", "close", "price", "last"):
        if isinstance(bar, dict) and isinstance(bar.get(k), (int, float)):
            return float(bar[k])
    if isinstance(bar, (int, float)):
        return float(bar)
    return None


def ingest(msg, closes):
    bars = msg.get("bars") or msg.get("bar") or msg.get("data") or {}
    if isinstance(bars, dict):
        items = bars.items()
    elif isinstance(bars, list):
        items = [(b.get("asset") or b.get("symbol"), [b]) for b in bars
                 if isinstance(b, dict)]
    else:
        items = []
    for asset, series in items:
        if asset not in ASSETS:
            continue
        if isinstance(series, dict):
            series = [series]
        for bar in series or []:
            c = bar_close(bar)
            if c and c > 0:
                closes[asset].append(c)


def ema(hist, n):
    if not hist:
        return 0.0
    k = 2.0 / (n + 1)
    v = hist[0]
    for x in hist[1:]:
        v = x * k + v * (1 - k)
    return v


def rsi(hist, n=14):
    if len(hist) < 3:
        return 50.0
    seg = hist[-(n + 1):]
    gains = sum(max(seg[i] - seg[i - 1], 0.0) for i in range(1, len(seg)))
    losses = sum(max(seg[i - 1] - seg[i], 0.0) for i in range(1, len(seg)))
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + gains / losses)


def momentum(hist, n):
    if len(hist) < 2:
        return 0.0
    n = min(n, len(hist) - 1)
    return hist[-1] / hist[-1 - n] - 1.0


def allocate(scores, exposure):
    picks = [(a, s) for a, s in scores if s > 0][:MAX_NAMES]
    if not picks:
        return {}
    total = sum(s for _, s in picks)
    weights = {a: round(min(CAP, exposure * s / total), 6) for a, s in picks}
    return {a: w for a, w in weights.items() if w > 0.001}


def main():
    closes = {a: [] for a in ASSETS}
    weights, peaks, batch_no, order_count = {}, {}, 0, 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        kind = msg.get("type")
        if kind == "done":
            break
        if kind != "batch":
            continue
        ingest(msg, closes)
        batch_no += 1
        seq = msg.get("seq", batch_no - 1)

        stopped = False
        for a in list(weights):
            if closes[a]:
                peaks[a] = max(peaks.get(a, closes[a][-1]), closes[a][-1])
                if closes[a][-1] / peaks[a] - 1.0 <= STOP:
                    del weights[a]
                    peaks.pop(a, None)
                    stopped = True

        force = batch_no >= 60 and order_count < 10
        if stopped or force or batch_no == 1 or batch_no % REBALANCE_EVERY == 0:
            dips, trends, breadth = [], [], 0
            for a in ASSETS:
                hist = closes[a]
                if len(hist) < 5:
                    continue
                price = hist[-1]
                dev = price / ema(hist, 21) - 1.0       # stretch vs trend
                r = rsi(hist)
                # Trend gate: only buy dips inside a broader uptrend.
                # The EMA21/55 cross lags badly after a V-shaped recovery
                # (it left the book empty in testing), so price reclaiming
                # the slow EMA also opens the gate.
                uptrend = (ema(hist, 21) >= ema(hist, 55) * 0.98
                           or price >= ema(hist, 55) * 0.995)
                if momentum(hist, 23) > 0:
                    breadth += 1
                if uptrend and r < RSI_BUY and dev < -0.005:
                    # Staged entry: deeper stretch + lower RSI = bigger
                    # score, but cap the stretch term so one capitulating
                    # name cannot swallow the whole book.
                    dips.append((a, min(-dev, 0.08) * 10.0
                                 + (RSI_BUY - r) / 50.0))
                elif uptrend and r < RSI_SELL:
                    trends.append((a, momentum(hist, 23) + 0.01))
                elif momentum(hist, 23) > 0.02:
                    # Gate closed but strongly rising: keep a toehold
                    # candidate so a recovery is never fully missed.
                    trends.append((a, momentum(hist, 23) * 0.3))
            dips.sort(key=lambda x: (-x[1], x[0]))
            trends.sort(key=lambda x: (-x[1], x[0]))
            exposure = 0.95 if breadth >= 4 else 0.65 if breadth >= 2 else 0.35
            if dips:
                # Fill remaining slots with trend names at reduced weight.
                merged = dips + [(a, s * 0.4) for a, s in trends
                                 if a not in dict(dips)]
                new = allocate(merged, exposure)
            else:
                # No dips: stay half-invested in trend leaders rather
                # than sitting in cash through an uptrend.
                new = allocate(trends, exposure * 0.55)
            if force and new == weights and (dips or trends):
                top = (dips or trends)[0][0]
                new = dict(new)
                new[top] = round(max(0.05, new.get(top, 0.12) - 0.03), 6)
            order_count += sum(
                1 for a in set(new) | set(weights)
                if abs(new.get(a, 0.0) - weights.get(a, 0.0)) > 0.002)
            for a in new:
                if a not in weights and closes[a]:
                    peaks[a] = closes[a][-1]
            weights = new

        orders = [{"asset": a, "symbol": a, "side": "buy",
                   "target_weight": w, "weight_bps": int(round(w * 10000))}
                  for a, w in sorted(weights.items())]
        reply = {"type": "reply", "seq": seq, "weights": weights,
                 "target_weights": weights,
                 "weights_bps": {a: int(round(w * 10000))
                                 for a, w in weights.items()},
                 "orders": orders}
        sys.stdout.write(json.dumps(reply, sort_keys=True,
                                    separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
