"""Records real CoinGecko answers as fixtures for chartrunner-hermes price_check (and the wallet spike). Reads only.

Key from COINGECKO_API_KEY; it is never printed and never written. Output: spike/fixtures/*.json with the raw body
and the read time.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://pro-api.coingecko.com/api/v3"
OUT = Path(__file__).resolve().parent / "fixtures"
SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
BONK = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def get(path: str, params: dict[str, str]) -> tuple[int, object]:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}" if params else f"{BASE}{path}"
    req = urllib.request.Request(url, headers={"accept": "application/json", "x-cg-pro-api-key": os.environ["COINGECKO_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as exc:
        return exc.code, {"error": f"HTTP {exc.code}"}


def save(name: str, path: str, params: dict[str, str]) -> None:
    t = time.time()
    status, body = get(path, params)
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps({"path": path, "params": params, "status": status,
                                                  "read_at_unix": int(t), "body": body}, indent=1) + "\n")
    print(name, status)


def main() -> None:
    addrs = ",".join([SOL, USDC, JUP, BONK])
    save("simple_token_price", f"/onchain/simple/networks/solana/token_price/{addrs}",
         {"include_total_reserve_in_usd": "true"})
    save("simple_token_price_all_flags", f"/onchain/simple/networks/solana/token_price/{addrs}",
         {"include_total_reserve_in_usd": "true", "include_inactive_source": "true", "include_24hr_vol": "true",
          "include_market_cap": "true", "include_24hr_price_change": "true"})
    # Freshness fallback: top pool of a token and its last trades.
    save("token_pools_bonk", f"/onchain/networks/solana/tokens/{BONK}/pools", {"page": "1"})
    # Unknown token (a random valid-looking mint): shows how a missing price looks.
    save("simple_token_price_unknown", "/onchain/simple/networks/solana/token_price/11111111111111111111111111111112",
         {"include_total_reserve_in_usd": "true"})


if __name__ == "__main__":
    main()
