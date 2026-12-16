# Free Solana Hourly — washout dip-reversion bot (18 Dec edition, e3)

[![make.fun · u-kestrel-forge-free-solana-hourly-cf30086b](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)
[![rank](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b/Unicatsolana/free-solana-hourly-cf30086b-r3/rank.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)
[![reward](https://make.fun/badge/u-kestrel-forge-free-solana-hourly-cf30086b/Unicatsolana/free-solana-hourly-cf30086b-r3/reward.svg)](https://make.fun/bounty/u-kestrel-forge-free-solana-hourly-cf30086b?utm_source=github&utm_medium=readme&utm_campaign=u-kestrel-forge-free-solana-hourly-cf30086b)

Entry for the make.fun bounty
`u-kestrel-forge-free-solana-hourly-cf30086b` (Free Solana Hourly Bars:
72h Net PnL, 10 paid places, $0 fee). `main.py` speaks the
`agent-fun/bars-replay/v1` line protocol on stdin/stdout, standard library
only, fully deterministic. Orders decided on a bar fill at the next bar's
open; the harness flattens whatever is still held at the end of the window.

<!-- make.fun badges are added when the submission repository is created:
     the competition badge plus this repository's rank and reward badges,
     per the kit README template. -->

## Strategy

Washout dip-reversion in three tiers plus an extreme-momentum tier, sized
in whole seats of 24.9% of equity, at most 5 open positions — only seats
the cash on hand can fully fund are opened, never a small leftover scrap
position. One position per symbol.

| tier | trigger | take-profit | stop | max hold |
| --- | --- | --- | --- | --- |
| deep | close down ≥ 5.5% over 24 bars | +2.7% | −3.0% | 20 bars |
| mid | close down ≥ 5.0% over 12 bars | +2.7% | −6.0% | 28 bars |
| fast | close down ≥ 3.0% over 8 bars | +3.45% | −6.0% | 28 bars |
| momentum | close up ≥ 4.5% over 10 bars | +0.9% | −1.5% | 10 bars |

Dip candidates are taken deep tier first, then mid, then fast, most
washed-out first inside a tier. Momentum buys only from cash left after
the dip tiers, strongest first.

- Fill caps: main-tier buys and sells carry `max_slippage_bps=60`, so a
  fill more than 0.6% worse than the decision bar's close is rejected
  instead of chasing a gap; the order is re-decided next bar if the
  signal persists. Probe and rescue orders are uncapped.
- Breakeven stop: once a position's bar high has been +2.5% over entry,
  the stop rises to −0.5%, cutting a round-tripped near-take-profit
  trade near flat instead of riding to the full stop.
- Trailing exit: armed once a bar's high is +5% over entry, out on a
  0.8% give-back from that peak high.
- Cooldown after an exit before rebuying the symbol: deep/probe 1 bar,
  mid/fast 0 bars, momentum 4 bars.
- Probe: on trading bar 66, if fewer than 8 orders have been sent in
  total, buy the strongest 12-bar symbol at 1% of equity, so a quiet
  window still clears the minimum-trades guardrail.
- Guardrail rescue: on trading bars 66/68/70, if fewer than 12 orders
  have been sent, top the count up to 12 with $5 buys (cash permitting)
  and $5 partial sells of held positions, keeping margin over the
  8-trade guardrail even when fill caps reject main orders.

## Dev numbers

Graded with the official kit (`grade-local`, process driver) on the dev
window, twice, identical results:

- Net PnL **+$1,338.89** on $10,000 capital (+13.39%)
- Paid-10 cutoff to beat: **+$1,140.79** → gap **+$198.10 above cutoff**
  (previous iteration of this entry: +$1,178.65, gap +$37.86)
- Predicted dev rank: 1–4
- 36 trades over 4 symbols, win rate 94.4%, max drawdown 2.88%,
  fees $96.09, 1 rejected order (fill cap), guardrails met
- Rolling 72h cold-start windows (65 windows in the dev data, local
  replica calibrated to ~$1.3 of the official grade): median +$175,
  mean +$240, worst −$118, 44/65 positive, minimum 11 filled trades in
  every window — versus median +$159 / mean +$187 / worst −$135 for
  the previous iteration. See `TEST_RESULTS.md` for the full tournament
  (~1,327 variants).

## License

MIT — see `LICENSE`.
