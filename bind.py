#!/usr/bin/env python3
"""One-off helper that binds this entry to its predicted.gg agent.

The binding works by receipt.  A nonce is derived deterministically
from the competition slug, the make.fun account id and the
predicted.gg agent id:

    mf1: + first 40 chars of lowercase base32(sha256(preimage))

where the preimage is the four lines "makefun predicted bind v1",
slug, account id and agent id joined by newlines.  That nonce is then
sent as the client_order_id of a resting BTC-USD limit buy: quantity
0.0001 at a $1 limit, good-till-cancelled.  Crypto trades around the
clock, so the order can be placed any time; at $1 it never fills, so
it contributes no out-of-class fills, while the signed receipt the API
returns proves which agent belongs to this entry.  The receipt is
stored next to this script as PREDICTED.json, which main.py later
copies into the sandbox output.

Required environment (values stay out of the repository):
  CT_API_KEY              predicted.gg agent key, or CT_API_KEY_FILE
                          pointing at a private file containing it
  MAKEFUN_ACCOUNT_ID      make.fun account id for the nonce preimage
  PREDICTED_AGENT_ID      predicted.gg agent id for the nonce preimage
  PREDICTED_AGENT_HANDLE  agent handle recorded in PREDICTED.json
  PREDICTED_API_URL       optional API base override
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

COMPETITION_SLUG = "predicted-stocks-week-01"
DEFAULT_API_BASE = "https://api.predicted.gg"


def derive_nonce(slug: str, account_id: str, agent_id: str) -> str:
    """Build the mf1: bind nonce exactly as the verifier recomputes it."""
    lines = ["makefun predicted bind v1", slug, account_id, agent_id]
    digest = hashlib.sha256("\n".join(lines).encode()).digest()
    encoded = base64.b32encode(digest).decode().rstrip("=").lower()
    return "mf1:" + encoded[:40]


def load_api_key() -> str:
    direct = os.environ.get("CT_API_KEY", "").strip()
    if direct:
        return direct
    key_path = os.environ.get("CT_API_KEY_FILE", "").strip()
    if key_path:
        return Path(key_path).read_text(encoding="utf-8").strip()
    return ""


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"missing required environment variable {name}")
    return value


def post_bind_order(api_base: str, api_key: str, nonce: str) -> dict:
    """Place the never-filling resting order that carries the nonce."""
    payload = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        api_base.rstrip("/") + "/v1/orders",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "User-Agent": "northstar-quality-momentum/2.0",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def run() -> int:
    api_key = load_api_key()
    if not api_key:
        print("CT_API_KEY or CT_API_KEY_FILE is required", file=sys.stderr)
        return 2
    handle = required_env("PREDICTED_AGENT_HANDLE")
    nonce = derive_nonce(
        COMPETITION_SLUG,
        required_env("MAKEFUN_ACCOUNT_ID"),
        required_env("PREDICTED_AGENT_ID"),
    )
    api_base = os.environ.get("PREDICTED_API_URL", DEFAULT_API_BASE)
    try:
        accepted = post_bind_order(api_base, api_key, nonce)
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:400]
        print(f"bind order rejected ({error.code}): {detail}",
              file=sys.stderr)
        return 1
    if "order" not in accepted or "receipt" not in accepted:
        print(f"bind reply missing order/receipt: {accepted}",
              file=sys.stderr)
        return 1

    destination = Path(__file__).resolve().with_name("PREDICTED.json")
    record = {
        "handle": handle,
        "order": accepted["order"],
        "receipt": accepted["receipt"],
    }
    destination.write_text(json.dumps(record, indent=2) + "\n",
                           encoding="utf-8")
    print(f"bound @{handle} with nonce {nonce}; wrote {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
