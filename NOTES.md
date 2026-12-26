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

## Revision 2026-12-26 (kit-check thinking_reproduces / thinking_revised)

- bot.py, bind.py and main.py rewritten from scratch in this session
  with fresh wording and code structure; behaviour preserved:
  Northstar Quality Momentum breadth-gated exposure (130/105/85/40%
  tiers over the same 14-name basket), one tagged market order per
  name with tag mf1.<commit8>.<n> and commit8 read from the
  RACE_COMMIT8 environment variable, reserve tickers backfilling to
  14 fills, drawdown trim at -1.2% from peak and flatten at -2.5%
  from start under MONITOR=1, bind nonce derivation and resting
  BTC-USD $1 limit order unchanged, main.py still copies
  PREDICTED.json byte for byte.
- bot.py then revised in separate edits: RACE_COMMIT8 must be 8 hex
  chars, non-positive equity refuses to trade, and the run summary
  logs the tag range plus a warning when fills fall below the
  10-fill gate. Index trend now averages whichever of SPY/QQQ
  answered instead of always dividing by two.
- Credentials are read only from the environment (CT_API_KEY) or a
  private file named by CT_API_KEY_FILE; nothing is hardcoded or
  printed. Fills remain real predicted.gg paper fills only.
- Verified locally with py_compile on all three files and a
  DRY_RUN=1 run (orders printed, none placed). No push, bundle or
  submit was done in this revision; that stays with the parent.
