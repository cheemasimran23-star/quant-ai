# Architecture decisions

1. Polymarket and Hyperliquid have separate adapters and venue-specific execution,
   pricing, settlement, fee and risk models.
2. Directional prediction, passive market-making, gradient-tree long/short and
   bounce-trap strategies have separate attribution and risk budgets.
3. All strategies start in research/paper mode.
4. Promotion requires pre-registered metrics, walk-forward and out-of-sample tests,
   realistic costs, minimum samples, drawdown controls and independent review.
5. Live execution is deliberately absent from this starter and requires a separate
   security and operational review.
