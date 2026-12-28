# Solana 1H Bar Paper Sprint — entry

A deterministic paper-trading bot for the make.fun `solana-bars-1h`
template (`bars-forward-72h`, ranked by net PnL). Paper money only.

## Strategy

Defensive cross-sectional momentum over the 7-symbol universe
(FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF), hourly bars:

- Rank symbols by trailing 48-bar return.
- Hold the top 3 with positive 48h momentum at 25% of equity each;
  add a 4th position (full gross) when at least 4 symbols trend up.
- Hold cash when nothing trends up.
- Rebalance every 6 bars. Sells are sent first and buys deferred one
  bar so sale proceeds can fund them.
- 5% stop-loss versus position cost, checked every bar.
- Late trade-count insurance if fewer than 8 fills by scored bar 54.

Parameters were chosen for robustness on the dev window (136 hourly
bars, a broad downtrend), testing momentum lookbacks (6/12/24/48),
top-k (2/3/4), rebalance periods (6/12/24), EMA trend filters,
volatility adjustment/targeting, and stop-loss/take-profit variants
under next-open fills with 10bps fee + 5bps slippage + pool impact.
Longer lookbacks with a positive-momentum filter were clearly more
robust than short-lookback rotation, which churned and lost heavily.

Dev-window backtest (simulator, costs included): full window PnL
about -66 USDC on 10,000 with ~20 trades and ~1.5% max drawdown,
versus about -864 USDC for equal-weight buy-and-hold. Rolling 72h
windows inside dev: median about -45 USDC versus about -146 USDC
average for buy-and-hold.

## Run

The grader runs `python3 -P -s main.py`; `vendor/makefun_bars.py` is
the kit's Python shim, copied unchanged. No network, clock,
environment or randomness is used, so runs are byte-identical.

[![Contest](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7)
![Rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7/nvpusa1024/makefun-solana-1h-20261229/rank.svg)
![Reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7/nvpusa1024/makefun-solana-1h-20261229/reward.svg)

Entered in [Solana 1H Bar Paper Sprint](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7) on make.fun.
