"""S0 spike: does paging the pools megafilter count a whole cohort, and what does it cost?

Run in your own shell with the key in the environment (never pass it on the command line):
    COINGECKO_API_KEY=... python3 spike/count_cohort.py pump-fun 168 24

Prints: pools counted, pages, calls, seconds, whether paging ended on an empty page or an error. It only reads.
The DEX ids (pump-fun, pumpswap, raydium-launchlab, meteora-dbc) are guesses until /onchain/networks/solana/dexes
confirms them; the script lists the dexes first.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://pro-api.coingecko.com/api/v3/onchain"
MAX_CALLS = int(os.environ.get("SPIKE_MAX_CALLS", "1500"))  # guard for the shared Analyst quota


def get(path: str, params: dict[str, object]) -> dict:
    key = os.environ["COINGECKO_API_KEY"]
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"accept": "application/json", "x-cg-pro-api-key": key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def count(params: dict[str, object], state: dict[str, int]) -> dict[str, object]:
    """Page through one megafilter query. Reports pools, unique ids, pages and why paging ended."""
    ids: set[str] = set()
    n, page, end, created = 0, 1, "?", []
    while True:
        try:
            data = get("/pools/megafilter", {**params, "page": page}).get("data", [])
        except Exception as exc:  # noqa: BLE001 - spike reports whatever stops paging
            end = f"error on page {page}: {type(exc).__name__} {getattr(exc, 'code', '')}"; break
        state["calls"] += 1
        if not data:
            end = f"empty page {page}"; break
        n += len(data); page += 1
        for row in data:
            ids.add(str(row.get("id")))
            stamp = (row.get("attributes") or {}).get("pool_created_at")
            if stamp:
                created.append(stamp)
        if state["calls"] >= MAX_CALLS:
            end = f"stopped at {MAX_CALLS} calls"; break
    return {"pools": n, "unique": len(ids), "pages": page - 1, "end": end,
            "created_min": min(created) if created else None, "created_max": max(created) if created else None}


def main() -> None:
    dex, age_h, window_h = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    step_h = int(os.environ.get("SPIKE_STEP_H") or window_h)
    t0, state = time.time(), {"calls": 0}
    filters = {"all": {}, "reserve": {"reserve_in_usd_min": 1000},
               "alive": {"reserve_in_usd_min": 1000, "h24_volume_usd_min": 1}}
    totals = {k: 0 for k in filters}
    for lo in range(age_h, age_h + window_h, step_h):
        for name, extra in filters.items():
            params: dict[str, object] = {"networks": "solana", "dexes": dex, "pool_created_hour_min": lo,
                                         "pool_created_hour_max": lo + step_h, "sort": "pool_created_at_desc", **extra}
            r = count(params, state)
            totals[name] += int(r["pools"])
            print(json.dumps({"dex": dex, "hours": [lo, lo + step_h], "filter": name, **r}))
    print(json.dumps({"dex": dex, "totals": totals, "calls": state["calls"], "seconds": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
