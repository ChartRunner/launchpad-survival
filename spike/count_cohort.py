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


def main() -> None:
    dex, age_h, window_h = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    t0, calls = time.time(), 0
    dexes = get("/networks/solana/dexes", {"page": 1}); calls += 1
    print("dex ids page 1:", [d["id"] for d in dexes.get("data", [])][:40])
    for alive in (False, True):
        params: dict[str, object] = {"networks": "solana", "dexes": dex, "pool_created_hour_min": age_h,
                                     "pool_created_hour_max": age_h + window_h, "sort": "pool_created_at_desc"}
        if alive:
            params.update(reserve_in_usd_min=1000, h24_volume_usd_min=1)
        n, page, end = 0, 1, "?"
        while True:
            try:
                data = get("/pools/megafilter", {**params, "page": page}).get("data", [])
            except Exception as exc:  # noqa: BLE001 - spike reports whatever stops paging
                end = f"error on page {page}: {exc}"; break
            calls += 1
            if not data:
                end = f"empty page {page}"; break
            n += len(data); page += 1
            if calls >= MAX_CALLS:
                end = f"stopped at {MAX_CALLS} calls"; break
        print(json.dumps({"dex": dex, "alive_filter": alive, "pools": n, "pages": page - 1, "end": end}))
    print(json.dumps({"calls": calls, "seconds": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
