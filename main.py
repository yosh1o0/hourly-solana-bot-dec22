#!/usr/bin/env python3
"""Dip-buying mean-reversion hourly paper bot, bars-replay/v1.

Paper money only. Reads hello/batch/done JSON lines on stdin and
answers each batch with one reply line of buy/sell orders.
Strategy: 23h trend gate, RSI(12) oversold dip-buying with an
overheat penalty, rebalanced every 4 bars into at most 4 names
capped at 22% each, -7% stop-loss.
"""
import json
import math
import sys

REBALANCE_EVERY = 4
MAX_NAMES = 4
NAME_CAP = 0.22
STOP_LOSS = 0.07
SLIPPAGE_BPS = 50


def ema(values, span):
    k = 2.0 / (span + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


def rsi(closes, period=12):
    if len(closes) <= period:
        return 50.0
    gains = losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        change = closes[i] / closes[i - 1] - 1.0
        if change > 0:
            gains += change
        else:
            losses -= change
    if losses == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gains / losses)


def score_asset(closes):
    trend = closes[-1] / closes[-24] - 1.0 if len(closes) > 23 else 0.0
    gate = ema(closes[-48:], 21)
    above_gate = closes[-1] > gate * 0.97
    r = rsi(closes)
    dip = max(0.0, (45.0 - r)) / 45.0
    overheat = max(0.0, (r - 72.0)) / 28.0
    pullback = closes[-1] / max(closes[-24:]) - 1.0
    score = 1.6 * dip + 0.5 * trend - 1.2 * overheat
    if pullback < -0.04 and above_gate:
        score += 0.35
    if not above_gate and trend < -0.08:
        score -= 0.8
    return score


class Bot:
    def __init__(self, hello):
        self.symbols = {s["symbol"]: s for s in hello["symbols"]}
        self.quote_scale = hello["capital"]["quote_scale"]
        self.caps = hello["caps"]
        self.min_notional = int(hello["fees"]["min_notional_quote_units"])
        self.warmup = int(hello.get("warmup_bars", 0))
        self.closes = {name: [] for name in self.symbols}
        self.latest = {}
        self.cash = int(hello["capital"]["quote_units"])
        self.equity = self.cash
        self.positions = {}
        self.orders_sent = 0
        self.seq = -1

    def position_value(self, symbol):
        held = self.positions.get(symbol)
        bar = self.latest.get(symbol)
        if not held or bar is None:
            return 0
        meta = self.symbols[symbol]
        numerator = held["qty"] * int(bar["c"]) * 10 ** self.quote_scale
        denominator = 10 ** (meta["qty_scale"] + meta["price_scale"])
        return numerator // denominator

    def weight(self, symbol):
        return self.position_value(symbol) / self.equity if self.equity > 0 else 0.0

    def buy(self, name, delta_weight):
        room = NAME_CAP * self.equity - self.position_value(name)
        spend = int(min(delta_weight * self.equity, room, self.cash * 0.98))
        floor = max(self.min_notional, int(0.008 * self.equity))
        if spend < floor:
            return None
        self.cash -= spend
        return {"side": "buy", "symbol": name,
                "notional_quote_units": str(spend),
                "max_slippage_bps": SLIPPAGE_BPS}

    def sell(self, name, qty):
        qty = int(qty)
        if qty <= 0:
            return None
        return {"side": "sell", "symbol": name, "qty": str(qty),
                "max_slippage_bps": SLIPPAGE_BPS}

    def target_weights(self, scores):
        ranked = sorted(scores, key=lambda n: scores[n], reverse=True)
        picked = [n for n in ranked if scores[n] > 0][:MAX_NAMES]
        if not picked:
            return {}
        breadth = sum(1 for n in scores if scores[n] > 0) / len(scores)
        exposure = 0.40 + 0.50 * breadth
        strength = {n: max(scores[n], 0.01) for n in picked}
        total = sum(strength.values())
        weights = {n: exposure * strength[n] / total for n in picked}
        for _ in range(4):
            excess = sum(w - NAME_CAP for w in weights.values() if w > NAME_CAP)
            if excess <= 0:
                break
            room = [n for n in picked if weights[n] < NAME_CAP]
            weights = {n: min(w, NAME_CAP) for n, w in weights.items()}
            if not room:
                break
            for n in room:
                weights[n] += excess / len(room)
        return {n: min(w, NAME_CAP) for n, w in weights.items()}

    def rebalance(self, scores):
        targets = self.target_weights(scores)
        orders = []
        band = 0.02 if self.seq >= 42 and self.orders_sent < 10 else 0.04
        for name in list(self.positions):
            held = self.positions[name]
            target = targets.get(name, 0.0)
            current = self.weight(name)
            if target <= 0:
                order = self.sell(name, held["qty"])
            elif current - target > band:
                order = self.sell(name, held["qty"] * (current - target) / current)
            else:
                continue
            if order:
                orders.append(order)
        for name, target in targets.items():
            delta = target - self.weight(name)
            if delta > band:
                order = self.buy(name, delta)
                if order:
                    orders.append(order)
        return orders

    def risk_exits(self, scores):
        orders = []
        for name, held in list(self.positions.items()):
            closes = self.closes[name]
            if not closes or held["qty"] <= 0 or held["cost"] <= 0:
                continue
            meta = self.symbols[name]
            cost_price = held["cost"] / 10 ** self.quote_scale / (
                held["qty"] / 10 ** meta["qty_scale"])
            pnl = closes[-1] / cost_price - 1.0 if cost_price else 0.0
            if pnl <= -STOP_LOSS or rsi(closes) >= 82:
                order = self.sell(name, held["qty"])
                if order:
                    orders.append(order)
        return orders

    def on_batch(self, batch):
        self.seq = batch["seq"]
        for bar in batch["bars"]:
            name = bar["symbol"]
            if name not in self.symbols:
                continue
            self.latest[name] = bar
            price = int(bar["c"]) / 10 ** self.symbols[name]["price_scale"]
            if price > 0:
                history = self.closes[name]
                history.append(price)
                del history[:-240]
        account = batch["account"]
        self.cash = int(account["cash_quote_units"])
        self.equity = int(account["equity_quote_units"])
        self.positions = {
            p["symbol"]: {"qty": int(p["qty"]),
                          "cost": int(p["cost_quote_units"])}
            for p in account["positions"] if int(p["qty"]) > 0
        }
        if self.seq < self.warmup or self.equity <= 0:
            return []
        ready = [n for n in self.symbols if len(self.closes[n]) >= 3]
        if len(ready) < 3:
            return []
        scores = {n: score_asset(self.closes[n]) for n in ready}
        # Revision: after a V-shaped recovery the gate alone left the
        # book empty, so strong RSI dips get a staged-entry bonus.
        for name in ready:
            if rsi(self.closes[name]) < 32:
                scores[name] += 0.20
        due = self.seq % REBALANCE_EVERY == 0 or not self.positions
        if self.seq >= 42 and self.orders_sent < 10:
            due = True
        orders = self.rebalance(scores) if due else self.risk_exits(scores)
        self.orders_sent += len(orders)
        return orders[: self.caps["max_orders_per_bar"]]


def main():
    bot = None
    counter = 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        kind = message.get("type")
        if kind == "hello":
            bot = Bot(message)
        elif kind == "batch" and bot is not None:
            orders = []
            for order in bot.on_batch(message):
                counter += 1
                orders.append({"side": order["side"],
                               "client_id": "o%d" % counter,
                               **{k: v for k, v in order.items() if k != "side"}})
            sys.stdout.write(json.dumps(
                {"type": "reply", "seq": message["seq"], "orders": orders},
                separators=(",", ":")) + "\n")
            sys.stdout.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
