"""Solana hourly bars bot: start like buy-and-hold, then rotate to strength.

The hello message lists the seven symbols, each batch carries one hourly
bar per symbol, and orders decided on a bar fill at the next bar's open.
Beating the buy-and-hold baseline over 72 hours needs the same market
exposure it has, minus its losers: so the first tradable bar buys every
priced symbol in equal slices (about 94% invested, like the baseline),
and from then on the bot only does three things. It cuts a position
that falls 3% from cost, it trails a winner that gives back 2.5 points
from a peak above +6%, and every six bars it rotates: sell symbols with
negative 6/12-hour momentum, then spend spare cash on the strongest
symbols up to a 23% weight each. Fees are 10 bps plus slippage, so
trading is deliberately infrequent; the seven opening buys plus the
rotations clear the eight-trade guardrail, and the stops keep drawdown
well inside the 25% limit. Deterministic throughout: no clock, no
randomness, symbols always handled in sorted order.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

OPENING_WEIGHT_BPS = 1350         # 13.5% per symbol, seven symbols
TARGET_WEIGHT_BPS = 2300          # rotation buys stop at 23% (cap is 25%)
MAX_SLIPPAGE_BPS = 400
STOP_LOSS = -0.03
TRAIL_ARM = 0.06
TRAIL_GIVEBACK = 0.025
REBALANCE_EVERY = 6               # bars between momentum rotations
SELL_MOMENTUM = -0.015            # sell when the momentum score is worse
BUY_MOMENTUM = 0.005              # buy only clearly positive momentum
CASH_DEPLOY_BPS = 1800            # deploy when cash exceeds 18% of equity
LAST_ENTRY_SEQ = 66               # final window is 72 bars; no late chases

history = {}                      # symbol -> [close, ...] as ints
peak_pnl = {}                     # symbol -> best pnl ratio seen while held
last_order_seq = {}               # symbol -> seq of our last order in it
opened = False
trades_sent = 0


def momentum(symbol):
    """6-hour return plus half the 12-hour return, or None if too short."""
    closes = history.get(symbol, [])
    if len(closes) < 7 or closes[-7] <= 0:
        return None
    score = closes[-1] / closes[-7] - 1.0
    if len(closes) >= 13 and closes[-13] > 0:
        score += 0.5 * (closes[-1] / closes[-13] - 1.0)
    return score


def recently_ordered(state, symbol):
    """True while an order from the last two bars may still be filling."""
    return state.seq - last_order_seq.get(symbol, -10) < 2


def buy_order(state, symbol, amount):
    """A buy sized down until its modelled price impact is acceptable."""
    minimum = int(state.hello["fees"]["min_notional_quote_units"])
    amount = min(amount, state.weight_room(symbol), state.cash)
    while amount >= minimum:
        impact = state.impact_bps(symbol, amount)
        if impact is None or impact <= 60:
            break
        amount //= 2
    if amount < minimum:
        return None
    last_order_seq[symbol] = state.seq
    return {
        "side": "buy",
        "symbol": symbol,
        "notional_quote_units": amount,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def sell_order(state, symbol, qty):
    if qty <= 0:
        return None
    last_order_seq[symbol] = state.seq
    peak_pnl.pop(symbol, None)
    return {
        "side": "sell",
        "symbol": symbol,
        "qty": qty,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def opening_orders(state):
    """Equal slices of every priced symbol, like the baseline but 94% in."""
    priced = sorted(
        s["symbol"] for s in state.hello["symbols"] if state.close(s["symbol"])
    )
    if not priced:
        return []
    slice_units = state.equity * OPENING_WEIGHT_BPS // 10000
    orders = []
    for symbol in priced:
        order = buy_order(state, symbol, slice_units)
        if order is not None:
            orders.append(order)
    return orders


def exit_orders(state):
    """Stops and trailing exits, checked on every bar."""
    orders = []
    for symbol in sorted(state.positions):
        if recently_ordered(state, symbol):
            continue
        holding = state.positions[symbol]
        if holding.cost <= 0:
            continue
        pnl = state.value(symbol, holding.qty) / holding.cost - 1.0
        peak_pnl[symbol] = max(peak_pnl.get(symbol, pnl), pnl)
        stopped = pnl <= STOP_LOSS
        trailed = (
            peak_pnl[symbol] >= TRAIL_ARM
            and pnl <= peak_pnl[symbol] - TRAIL_GIVEBACK
        )
        if stopped or trailed:
            order = sell_order(state, symbol, holding.qty)
            if order is not None:
                orders.append(order)
    return orders


def rotation_orders(state, already_selling):
    """Every six bars: drop negative momentum, fund the strongest names."""
    if state.seq < 12 or state.seq % REBALANCE_EVERY != 0:
        return []
    scores = {}
    for entry in state.hello["symbols"]:
        score = momentum(entry["symbol"])
        if score is not None:
            scores[entry["symbol"]] = score
    if not scores:
        return []

    orders = []
    for symbol in sorted(state.positions):
        if symbol in already_selling or recently_ordered(state, symbol):
            continue
        if scores.get(symbol, 0.0) < SELL_MOMENTUM:
            order = sell_order(state, symbol, state.positions[symbol].qty)
            if order is not None:
                orders.append(order)

    # Sell proceeds cannot fund buys in the same reply, so buys below
    # spend only cash already on hand; freed cash deploys next rotation.
    if state.seq <= LAST_ENTRY_SEQ and state.cash * 10000 > state.equity * CASH_DEPLOY_BPS:
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        for symbol, score in ranked[:2]:
            if score < BUY_MOMENTUM or recently_ordered(state, symbol):
                continue
            room = state.equity * TARGET_WEIGHT_BPS // 10000 - state.value(
                symbol, state.positions[symbol].qty if symbol in state.positions else 0
            )
            order = buy_order(state, symbol, min(room, state.cash * 45 // 100))
            if order is not None:
                orders.append(order)
    return orders


def guardrail_order(state):
    """One small rotation if the eight-trade minimum is still at risk."""
    if trades_sent >= 9 or state.seq < 30 or not state.positions:
        return []
    scored = []
    for symbol in sorted(state.positions):
        if recently_ordered(state, symbol):
            continue
        score = momentum(symbol)
        scored.append((score if score is not None else 0.0, symbol))
    if not scored:
        return []
    _score, weakest = min(scored)
    qty = state.positions[weakest].qty // 4
    order = sell_order(state, weakest, qty)
    return [order] if order is not None else []


def on_batch(state, batch):
    global opened, trades_sent
    for bar in batch["bars"]:
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []
    if not opened:
        orders = opening_orders(state)
        if orders:
            opened = True
            trades_sent += len(orders)
        return orders
    orders = exit_orders(state)
    selling = {order["symbol"] for order in orders}
    orders += rotation_orders(state, selling)
    if not orders:
        orders = guardrail_order(state)
    cap = state.hello["caps"]["max_orders_per_bar"]
    orders = orders[:cap]
    trades_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
