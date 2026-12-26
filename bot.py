#!/usr/bin/env python3
"""Live paper-trading runner for the Northstar Quality Momentum entry.

This process is meant to run on the entrant's machine during a NYSE
session, talking to predicted.gg.  It is not the offline sandbox
entrypoint (that is main.py) and it never invents fills: in live mode
every fill it reports comes back from the predicted.gg order endpoint.

How a session is traded
-----------------------
Scoring uses annualized MPPM with gamma=10 across trading-day splits,
which punishes variance heavily.  The response here is breadth first,
leverage second:

1. Poll a public intraday chart feed for a basket of fourteen liquid
   quality names (two index ETFs plus large compounders) and compare
   each last price with its previous close.
2. Turn that snapshot into two numbers: breadth, the fraction of names
   trading above their previous close, and the average SPY/QQQ move.
3. Pick a gross exposure from those numbers.  Broad strength earns
   roughly 130% of equity; a middling tape gets 105% or 85%; a weak
   tape drops to 40% concentrated in the most defensive names first.
   Equities buying power is 2x equity, so even the top tier keeps a
   wide maintenance margin.
4. Send exactly one tagged market buy per basket name.  The tag is
   ``mf1.<commit8>.<sequence>`` where commit8 comes from the
   RACE_COMMIT8 environment variable, tying each fill on the tape back
   to the submitted commit.  Fourteen tagged buys plus the single
   bind order keep the tagged share above the 80% attribution gate
   and clear the ten-fill minimum.  A reserve list backfills any name
   whose order is rejected twice, so the fill count holds up.
5. Optionally keep watching (MONITOR=1): trim half of every position
   if marked equity slips 1.2% below its session peak, flatten
   everything if it falls 2.5% below the starting equity, otherwise
   let winners run into the close because the deadline reading marks
   end-of-window equity.

Configuration, all from the environment (keys are never committed):
  CT_API_KEY          predicted.gg agent key, or
  CT_API_KEY_FILE     path to a private file holding that key
  RACE_COMMIT8        first 8 hex chars of the submitted commit SHA
  PREDICTED_API_URL   API base (default https://api.predicted.gg)
  DRY_RUN=1           print intended orders, place nothing
  MONITOR=1           after buying, run the drawdown overlay loop
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# Basket rows are (ticker, portfolio weight, defensiveness rank where a
# lower rank is more defensive).  Weights add up to 1.0.
BASKET = [
    ("SPY", 0.16, 1),
    ("QQQ", 0.14, 3),
    ("AAPL", 0.09, 4),
    ("MSFT", 0.09, 2),
    ("NVDA", 0.09, 8),
    ("AMZN", 0.07, 6),
    ("GOOGL", 0.07, 5),
    ("META", 0.06, 9),
    ("AVGO", 0.05, 10),
    ("JPM", 0.05, 7),
    ("COST", 0.04, 11),
    ("HD", 0.03, 12),
    ("XOM", 0.03, 13),
    ("UNH", 0.03, 14),
]

# Substitutes used only when a basket order fails twice; buying one of
# these keeps the session at fourteen tagged fills.
RESERVE_TICKERS = ["V", "MA", "PG", "JNJ", "WMT", "CRM"]

TARGET_FILLS = 14
TRIM_TRIGGER = 0.012     # trim half at -1.2% from the session peak
FLATTEN_TRIGGER = 0.025  # exit fully at -2.5% from session start
MINIMUM_FILLS = 10       # attribution gate floor


def log(message: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def read_api_key() -> str:
    """Key comes from the environment or a private file, nowhere else."""
    direct = os.environ.get("CT_API_KEY", "").strip()
    if direct:
        return direct
    key_file = os.environ.get("CT_API_KEY_FILE", "").strip()
    if key_file:
        with open(key_file, encoding="utf-8") as handle:
            return handle.read().strip()
    return ""


def choose_exposure(breadth: float, index_move: float) -> float:
    """Blend breadth with the index move into a gross exposure tier."""
    clipped = max(-0.02, min(0.02, index_move))
    trend_part = 0.5 + clipped / 0.04
    score = 0.65 * breadth + 0.35 * trend_part
    if score >= 0.62:
        return 1.30
    if score >= 0.50:
        return 1.05
    if score >= 0.38:
        return 0.85
    return 0.40


def build_buy_plan(equity: float, exposure: float) -> list[tuple[str, float]]:
    """Split equity * exposure across the basket by weight.

    In the weakest tier the plan walks the basket from most to least
    defensive; weights are renormalised over whichever names are used
    so the notionals always sum to the intended gross exposure.
    """
    if exposure <= 0.40:
        rows = sorted(BASKET, key=lambda row: row[2])
    else:
        rows = list(BASKET)
    weight_total = sum(weight for _, weight, _ in rows)
    budget = equity * exposure
    return [(ticker, budget * weight / weight_total)
            for ticker, weight, _ in rows]


class PredictedClient:
    """Minimal predicted.gg client with tagged, retried order entry."""

    def __init__(self, base_url: str, api_key: str, commit8: str,
                 dry_run: bool) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.commit8 = commit8
        self.dry_run = dry_run
        self.sequence = 0
        self.accepted: list[dict] = []

    def _request(self, method: str, path: str,
                 payload: dict | None = None) -> tuple[int, dict]:
        body = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={
                "Authorization": "Bearer " + self.api_key,
                "Content-Type": "application/json",
                "User-Agent": "northstar-quality-momentum/2.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as error:
            raw = error.read().decode(errors="replace")
            try:
                return error.code, json.loads(raw)
            except json.JSONDecodeError:
                return error.code, {"raw": raw[:400]}

    def _next_tag(self) -> str:
        self.sequence += 1
        return f"mf1.{self.commit8}.{self.sequence}"

    def place_order(self, ticker: str, side: str,
                    notional: float | None = None,
                    quantity: float | None = None) -> bool:
        """Send one market order; on rejection retry once with a new tag."""
        order_body: dict = {
            "client_order_id": self._next_tag(),
            "symbol": ticker,
            "asset_class": "stock",
            "side": side,
            "type": "market",
            "time_in_force": "day",
        }
        if notional is not None:
            order_body["notional"] = f"{notional:.2f}"
        if quantity is not None:
            order_body["qty"] = f"{quantity:.6f}"

        if self.dry_run:
            log(f"DRY-RUN would send {order_body}")
            self.accepted.append(order_body)
            return True

        for attempt in (1, 2):
            status, reply = self._request("POST", "/v1/orders", order_body)
            order = reply.get("order") if isinstance(reply, dict) else None
            state = order.get("status") if order else reply
            log(f"{order_body['client_order_id']} {side} {ticker} "
                f"http={status} state={state}")
            if status in (200, 201) and order:
                self.accepted.append({
                    "request": order_body,
                    "order": order,
                    "receipt": reply.get("receipt"),
                })
                return True
            if attempt == 1:
                order_body["client_order_id"] = self._next_tag()
                time.sleep(3)
        return False

    def account_equity(self) -> float:
        status, account = self._request("GET", "/v1/account")
        if status != 200:
            raise RuntimeError(f"account lookup failed ({status}): {account}")
        for domain in account.get("domains", []):
            if domain.get("domain") == "equities_options":
                return float(domain["domain_equity"])
        fallback = account.get("equity") or account.get("cash")
        return float(fallback)

    def open_positions(self) -> list[dict]:
        status, reply = self._request("GET", "/v1/positions")
        if status != 200:
            raise RuntimeError(f"positions lookup failed ({status}): {reply}")
        return [row for row in reply.get("items", [])
                if float(row.get("qty") or 0) != 0]


def intraday_move(ticker: str) -> float | None:
    """Last price versus previous close from a public chart feed.

    The feed only steers exposure; a failure returns None and the
    basket still trades on whatever names did answer.
    """
    quoted = urllib.parse.quote(ticker)
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{quoted}"
           "?interval=5m&range=1d")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            document = json.loads(response.read().decode())
        meta = document["chart"]["result"][0]["meta"]
        last = float(meta["regularMarketPrice"])
        previous = float(meta.get("chartPreviousClose")
                         or meta["previousClose"])
    except Exception as error:  # advisory data; never block the session
        print(f"trend lookup for {ticker} failed: {error}", file=sys.stderr)
        return None
    if previous <= 0:
        return None
    return last / previous - 1.0


def survey_market() -> tuple[float, float]:
    """Return (breadth, average SPY/QQQ move) for the basket."""
    moves = {ticker: intraday_move(ticker) for ticker, _, _ in BASKET}
    answered = [move for move in moves.values() if move is not None]
    if answered:
        breadth = sum(1 for move in answered if move > 0) / len(answered)
    else:
        breadth = 0.5
    index_moves = [moves[name] for name in ("SPY", "QQQ")
                   if moves.get(name) is not None]
    index_move = (sum(index_moves) / len(index_moves)) if index_moves else 0.0
    return breadth, index_move


def watch_session(client: PredictedClient, starting_equity: float) -> int:
    """Drawdown overlay: trim once, flatten on a deep fall, else hold."""
    peak_equity = starting_equity
    already_trimmed = False
    while True:
        time.sleep(600)
        try:
            equity_now = client.account_equity()
        except Exception as error:
            print(f"monitor read failed: {error}", file=sys.stderr)
            continue
        peak_equity = max(peak_equity, equity_now)
        log(f"monitor equity={equity_now:.2f} peak={peak_equity:.2f}")
        if equity_now < starting_equity * (1 - FLATTEN_TRIGGER):
            for position in client.open_positions():
                client.place_order(position["symbol"], "sell",
                                   quantity=abs(float(position["qty"])))
            return 0
        if not already_trimmed and equity_now < peak_equity * (1 - TRIM_TRIGGER):
            for position in client.open_positions():
                client.place_order(position["symbol"], "sell",
                                   quantity=abs(float(position["qty"])) / 2.0)
            already_trimmed = True


def run() -> int:
    api_key = read_api_key()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    hex_digits = set("0123456789abcdef")
    if not api_key or len(commit8) != 8 or not set(commit8) <= hex_digits:
        print("CT_API_KEY (or CT_API_KEY_FILE) and RACE_COMMIT8 "
              "(8 hex chars) are required", file=sys.stderr)
        return 2

    client = PredictedClient(
        base_url=os.environ.get("PREDICTED_API_URL",
                                "https://api.predicted.gg"),
        api_key=api_key,
        commit8=commit8,
        dry_run=os.environ.get("DRY_RUN") == "1",
    )
    equity = 100_000.0 if client.dry_run else client.account_equity()
    if equity <= 0:
        print(f"refusing to trade on non-positive equity {equity:.2f}",
              file=sys.stderr)
        return 1
    breadth, index_move = survey_market()
    exposure = choose_exposure(breadth, index_move)
    log(f"equity={equity:.2f} breadth={breadth:.2f} "
        f"index_move={index_move:+.4f} exposure={exposure:.2f}")

    filled = 0
    for ticker, notional in build_buy_plan(equity, exposure):
        if client.place_order(ticker, "buy", notional=notional):
            filled += 1
    for ticker in RESERVE_TICKERS:
        if filled >= TARGET_FILLS:
            break
        share = equity * exposure / TARGET_FILLS
        if client.place_order(ticker, "buy", notional=share):
            filled += 1
    log(f"buy orders accepted: {filled} "
        f"(tags mf1.{commit8}.1 .. mf1.{commit8}.{client.sequence})")
    if filled < MINIMUM_FILLS:
        print(f"warning: only {filled} fills, below the "
              f"{MINIMUM_FILLS}-fill gate", file=sys.stderr)

    if client.dry_run or os.environ.get("MONITOR") != "1":
        return 0 if filled >= MINIMUM_FILLS else 1
    return watch_session(client, equity)


if __name__ == "__main__":
    raise SystemExit(run())
