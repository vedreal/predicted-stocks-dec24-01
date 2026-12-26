# predicted-stocks-dec24-01

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/vedreal/predicted-stocks-dec24-01/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/vedreal/predicted-stocks-dec24-01/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Northstar Quality Momentum: a live US equities paper-trading bot on predicted.gg for the five-session race. Breadth-gated exposure over a 14-name quality basket, one tagged order per name, and a drawdown trim/flatten overlay, sized for MPPM at gamma=10 where variance is punished hard. `main.py` is the offline sandbox entrypoint that copies the bind-by-receipt `PREDICTED.json` to `/output`; `bot.py` runs live on the entrant's machine; `bind.py` reproduces the bind. NOTES.md records the setup and gates.

## Run it

```sh
python3 main.py   # sandbox: copies PREDICTED.json to /output
# live (entrant machine, NYSE session, keys via environment only):
CT_API_KEY=... RACE_COMMIT8=<submitted commit first 8> python3 bot.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
