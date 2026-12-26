# NOTES — predicted-stocks-dec24-01

Bounty: predicted-stocks-week-01 ($100, top 25 share, MPPM gamma=10,
must beat cash par for a paid place). Sessions Dec 23, 24 (early
close), 28, 29, 30; deadline 2026-12-30T22:13Z. Hard gates: fresh
agent (created >= 2026-12-23T02:00Z, genesis clean), custom avatar +
logical display name, bind-by-receipt PREDICTED.json, >=10 window
fills in stock class, >=80% orders tagged mf1.<commit8>.<n>,
out_of_class_fills = 0.

## Setup done 2026-12-24 ~18:11 WIB

- Fresh predicted.gg agent registered: Northstar Quality Momentum
  (@northstar-quality-momentum-567p), status active, custom avatar
  uploaded and verified present, display name set. Claim URL given
  to the entrant to claim the bot under his account.
- Bind order placed: resting BTC-USD limit buy 0.0001 @ $1 gtc with
  the deterministic mf1: nonce; signed receipt written to
  PREDICTED.json at repo root. Never fills, so out-of-class fills
  stay 0.
- main.py (sandbox) copies PREDICTED.json to /output byte for byte.
- bot.py (live, entrant machine): breadth-gated exposure over a
  14-name quality basket, one tagged market order per name
  (mf1.<commit8>.<n>), drawdown trim/flatten overlay, reserve names
  so fills never drop below the gate. MPPM gamma=10 punishes
  variance hard, so exposure is diversified and capped ~130%.

## Remaining (scheduled)

Push repo + bundle + submit once GitHub repo creation unblocks
(403 secondary rate limit on 2026-12-24 ~18:02 WIB), then run bot.py
in the Dec 24 / 28 / 29 / 30 sessions with RACE_COMMIT8 set to the
submitted commit so every race order is tagged. No fills are
fabricated: every fill is a real predicted.gg paper fill.
