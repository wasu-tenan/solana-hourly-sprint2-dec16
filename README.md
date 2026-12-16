# Solana hourly bars bot — hold the market, rotate to strength

[![make.fun · u-kestrel-forge-free-solana-hourly-cf30086b](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)
[![rank](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b/wasu-tenan/solana-hourly-sprint2-dec16/rank.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)
[![reward](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b/wasu-tenan/solana-hourly-sprint2-dec16/reward.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)

A deterministic Python bot for the solana-bars-1h template: seven
symbols (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF), hourly bars,
72-hour forward window, ranked by net PnL against a buy-and-hold
baseline, with at least 8 trades and at most 25% drawdown.

It opens like the baseline — equal 13.5% slices of every symbol, about
94% invested — then earns its edge by subtraction and rotation: a −3%
stop per position, a trailing exit on winners that give back 2.5
points from a peak above +6%, and a momentum rotation every six bars
that sells negative 6/12-hour momentum and spends spare cash on the
strongest symbols up to 23% weight each. See `STRATEGY.md`.

`main.py` is standard library only and talks to the harness through
`vendor/makefun_bars.py`, the kit's Python shim copied unchanged.
MIT licensed; see `LICENSE`.
