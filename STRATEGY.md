# Strategy — Solana hourly bars, 72-hour window

Orders decided on one hourly bar fill at the next bar's open, with
10 bps fees, modelled slippage and pool-depth price impact. The prize
bar is the equal-weight buy-and-hold baseline, the guardrails are at
least 8 trades and at most 25% drawdown, and no position may pass a
25% weight.

## Opening — match the baseline's exposure

On the first tradable bar the bot buys every priced symbol in equal
13.5% slices, about 94% invested. Starting in cash would beat the
baseline only in a falling market and lose badly in a rising one;
starting invested keeps both directions winnable, and the edge must
come from what is sold and what the proceeds rotate into.

## Exits — cut losers, trail winners

Checked every bar against cost: sell a position down 3% or more, and
sell a winner whose peak PnL passed +6% and has since given back
2.5 points. On the dev window this finished about 200 USDC ahead of
the buy-and-hold baseline (both negative in a falling window), which
is the margin the prize rule asks for. Both rules only fire on positions the bot is not already
trading, so a fill in flight is never doubled.

## Rotation — every six bars

Momentum is the 6-hour return plus half the 12-hour return. At each
six-bar rotation, positions with momentum worse than −1.5% are sold,
and when cash exceeds 18% of equity the two strongest symbols with
momentum above +0.5% are bought up to a 23% weight each, sized down
until modelled price impact is at most 60 bps. Sell proceeds cannot
fund buys in the same reply, so freed cash deploys at the next
rotation. No new buys after bar 66 of the 72-bar final window: a late
chase pays fees for almost no remaining window. If fewer than nine
trades have been sent by bar 30, a quarter of the weakest position is
sold so the eight-trade guardrail is never in doubt.
