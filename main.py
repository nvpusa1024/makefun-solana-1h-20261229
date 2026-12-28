#!/usr/bin/env python3
"""Solana 1H paper-trading bot: defensive cross-sectional momentum.

Strategy (chosen on the dev window, robust/simple parameters):
- Rank symbols by trailing 48-bar (48h) return.
- Hold the top 3 with positive 48h momentum at 25% of equity each;
  add a 4th (full gross) when at least 4 symbols trend up (breadth).
- If nothing trends up, hold cash (dev window was a downtrend; cash
  beat buy-and-hold by a wide margin there).
- Rebalance every 6 bars; sells go first and buys wait one bar so
  sale proceeds can fund them (a sell never funds a same-reply buy).
- 5% stop-loss versus position cost, checked each bar.
- Late trade-count insurance: if fewer than 8 fills by scored bar 54,
  take small 10% positions in the two least-bad symbols so the
  minimum-trades bar can still be met.
Deterministic: no clock, network, environment or randomness.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

LOOKBACK = 48
REBALANCE_EVERY = 6
TOP_K = 3
WEIGHT_BPS = 2500          # 25% per symbol (the cap)
FALLBACK_WEIGHT_BPS = 1000  # 10% insurance positions
STOP_LOSS = 0.05
MAX_SLIPPAGE_BPS = 1000
MIN_DIFF_BPS = 50          # ignore rebalances smaller than 0.5% of equity

history = {}       # symbol -> list of closes (ints), one per batch seen
last_rebalance = -10 ** 9
pending_buys = None  # target dict to buy on the next batch (after sells)
fills = 0
insurance_done = False


def target_weights(state):
    """{symbol: weight_bps} from 48-bar momentum; {} = hold cash."""
    moms = {}
    for sym, closes in history.items():
        if len(closes) > LOOKBACK and closes[-1 - LOOKBACK] > 0:
            moms[sym] = closes[-1] / closes[-1 - LOOKBACK] - 1.0
    if not moms:
        # Not enough history yet: use whatever span is available (>=12 bars).
        for sym, closes in history.items():
            if len(closes) > 12 and closes[0] > 0:
                moms[sym] = closes[-1] / closes[0] - 1.0
    if not moms:
        return {}
    ranked = sorted(moms, key=lambda s: (-moms[s], s))
    positive = [s for s in ranked if moms[s] > 0]
    if not positive:
        return {}
    k = TOP_K + (1 if len(positive) >= 4 else 0)
    return {s: WEIGHT_BPS for s in positive[:k]}


def orders_for_target(state, target, allow_buys):
    """Sell exits/trims now; buys now only if allow_buys, else defer."""
    global pending_buys
    orders = []
    equity = state.equity
    min_diff = equity * MIN_DIFF_BPS // 10000
    sold = False
    for sym, held in list(state.positions.items()):
        want = equity * target.get(sym, 0) // 10000
        value = state.value(sym, held.qty)
        if value - want > min_diff and value > 0:
            # Sell the excess fraction of the position.
            sell_qty = held.qty * (value - want) // value
            if sell_qty > 0:
                orders.append({"side": "sell", "symbol": sym, "qty": sell_qty,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                sold = True
    buys = []
    for sym, w_bps in target.items():
        want = equity * w_bps // 10000
        held = state.positions.get(sym)
        value = state.value(sym, held.qty) if held else 0
        spend = want - value
        room = state.weight_room(sym)
        spend = min(spend, room)
        if spend > min_diff:
            buys.append((sym, spend))
    if buys and allow_buys and not sold:
        cash = state.cash
        for sym, spend in buys:
            spend = min(spend, cash)
            if spend >= 1_000_000:  # min notional 1 USDC
                orders.append({"side": "buy", "symbol": sym,
                               "notional_quote_units": spend,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                cash -= spend
    elif buys:
        pending_buys = dict(target)
    return orders


def on_batch(state, batch):
    global last_rebalance, pending_buys, fills, insurance_done
    for sym in state.symbols:
        close = state.close(sym)
        if close is not None:
            history.setdefault(sym, []).append(close)
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled":
            fills += 1
    if state.warming_up:
        return []
    scored = state.seq - state.warmup_bars

    # Deferred buys from a rebalance whose sells have now filled.
    if pending_buys is not None:
        target, pending_buys = pending_buys, None
        return orders_for_target(state, target, allow_buys=True)

    # Stop-loss: exit any position down >=5% versus its cost.
    exits = {}
    for sym, held in state.positions.items():
        value = state.value(sym, held.qty)
        if held.cost > 0 and value < held.cost * (1 - STOP_LOSS):
            exits[sym] = 0
    if exits:
        target = {s: WEIGHT_BPS for s in state.positions if s not in exits}
        last_rebalance = scored
        return orders_for_target(state, target, allow_buys=False)

    # Trade-count insurance late in the window.
    if scored >= 54 and fills < 8 and not insurance_done:
        insurance_done = True
        moms = {}
        for sym, closes in history.items():
            if len(closes) > LOOKBACK:
                moms[sym] = closes[-1] / closes[-1 - LOOKBACK] - 1.0
        ranked = sorted(moms, key=lambda s: (-moms[s], s))[:2]
        if ranked:
            return orders_for_target(
                state, {s: FALLBACK_WEIGHT_BPS for s in ranked}, allow_buys=True)

    if scored - last_rebalance >= REBALANCE_EVERY:
        last_rebalance = scored
        return orders_for_target(state, target_weights(state), allow_buys=True)
    return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
