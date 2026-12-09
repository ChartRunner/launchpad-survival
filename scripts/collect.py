"""Daily collection: pools per Solana launchpad and age cohort, and how many still live. Reads only.

Writes data/YYYY-MM-DD.json and data/latest.json. Key from COINGECKO_API_KEY (environment or repo secret), never
from the command line. A count that could not be read is null with the reason, never 0.

Cohort d: pools created between d*24 and d*24+window hours ago. "Alive": reserve_in_usd >= reserve_min and 24 h
volume >= volume_min (config.json). Each cohort is read in step-hour slices and counted by unique pool id, because
the list changes while it is paged (spike 09.12.2026, plan/belege/2026-12-09-launchpad-spike.md in chartrunner-cli).
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
PRO_BASE = "https://pro-api.coingecko.com/api/v3/onchain"
DEMO_BASE = "https://api.coingecko.com/api/v3/onchain"
SAMPLE_PER_LAUNCHPAD = 5
FOLLOW_SAMPLE = 1000  # pools per launchpad and day that are followed forward
FOLLOW_DAYS = 30
MULTI_CHUNK = 30

Get = Callable[[str, dict[str, Any]], Any]


class Budget(Exception):
    pass


def coingecko_get(path: str, params: dict[str, Any]) -> Any:
    key = os.environ["COINGECKO_API_KEY"].strip()
    pro = os.environ.get("COINGECKO_KEY_TYPE", "pro").strip().lower() == "pro"
    base, header = (PRO_BASE, "x-cg-pro-api-key") if pro else (DEMO_BASE, "x-cg-demo-api-key")
    url = f"{base}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"accept": "application/json", header: key})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {exc.code} on {path}") from None  # no URL or headers in the message
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 3:
                time.sleep(3)
                continue
            raise RuntimeError(f"network error on {path}: {type(exc).__name__}") from None
    raise RuntimeError(f"gave up on {path}")


class Counter:
    def __init__(self, get: Get, max_calls: int):
        self.get, self.max_calls, self.calls = get, max_calls, 0

    def ids(self, params: dict[str, Any]) -> tuple[set[str], list[dict[str, Any]]]:
        """All pool ids for one megafilter query, paging until an empty page."""
        seen: set[str] = set()
        rows: list[dict[str, Any]] = []
        page = 1
        while True:
            if self.calls >= self.max_calls:
                raise Budget(f"call budget {self.max_calls} reached")
            data = (self.get("/pools/megafilter", {**params, "page": page}) or {}).get("data") or []
            self.calls += 1
            if not data:
                return seen, rows
            for row in data:
                pid = str(row.get("id") or "")
                if pid and pid not in seen:
                    seen.add(pid)
                    rows.append(row)
            page += 1


def cohort(counter: Counter, network: str, dex: str, days: int, window_h: int, step_h: int,
           alive: dict[str, Any]) -> dict[str, Any]:
    lo = days * 24
    base = {"networks": network, "dexes": dex, "sort": "pool_created_at_desc"}
    all_ids: set[str] = set()
    alive_ids: set[str] = set()
    alive_rows: list[dict[str, Any]] = []
    for start in range(lo, lo + window_h, step_h):
        window = {"pool_created_hour_min": start, "pool_created_hour_max": min(start + step_h, lo + window_h)}
        ids, _ = counter.ids({**base, **window})
        all_ids |= ids
        ids, rows = counter.ids({**base, **window, **alive})
        alive_rows += [r for r in rows if str(r.get("id")) not in alive_ids]
        alive_ids |= ids
    alive_ids &= all_ids  # count only pools of this cohort, so the rate never exceeds 100 %
    rate = round(len(alive_ids) / len(all_ids) * 100, 1) if all_ids else None
    return {"days": days, "created_hours_ago": [lo, lo + window_h], "pools": len(all_ids), "alive": len(alive_ids),
            "alive_pct": rate, "_alive_rows": alive_rows, "_all_ids": sorted(all_ids)}


def pool_address(row: dict[str, Any]) -> str | None:
    addr = (row.get("attributes") or {}).get("address")
    return str(addr) if addr else None


def rpc_exists(rpc_url: str, address: str) -> bool | None:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                       "params": [address, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}]}).encode()
    req = urllib.request.Request(rpc_url, data=body, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            out = json.load(r)
    except Exception:  # noqa: BLE001 - an unreadable answer is "not checked", never "missing"
        return None
    if "result" not in out:
        return None
    return out["result"].get("value") is not None


def pool_id_address(pid: str) -> str:
    return pid.split("_", 1)[1] if "_" in pid else pid


class Follow:
    """Cohorts followed forward: on day 1 a fixed sample of pool addresses is stored, then rechecked once a day.

    Older cohorts cannot be counted from the list, because CoinGecko stops listing dead pools (data 09.12.2026). A pool
    the multi endpoint no longer returns is counted as "not listed", which the page shows next to "not alive".
    """

    def __init__(self, folder: Path, counter: Counter, network: str, alive: dict[str, Any], now: datetime):
        self.folder, self.counter, self.network, self.alive, self.now = folder, counter, network, alive, now
        self.folder.mkdir(parents=True, exist_ok=True)

    def start(self, dex: str, ids: list[str], hours_ago: list[int]) -> None:
        created = (self.now - timedelta(hours=hours_ago[0])).strftime("%Y-%m-%d")
        path = self.folder / f"{created}-{dex}.json"
        if path.exists() or not ids:
            return
        seed = int(hashlib.sha256(f"{created}:{dex}".encode()).hexdigest()[:12], 16)
        sample = sorted(random.Random(seed).sample(ids, min(FOLLOW_SAMPLE, len(ids))))
        path.write_text(json.dumps({
            "dex": dex, "created_day": created, "created_hours_ago_at_start": hours_ago,
            "cohort_size_at_start": len(ids), "sample_seed": seed,
            "addresses": [pool_id_address(p) for p in sample], "checks": {},
        }, indent=1) + "\n")

    def _alive(self, attrs: dict[str, Any]) -> bool:
        try:
            reserve = float(attrs.get("reserve_in_usd") or 0)
            volume = float((attrs.get("volume_usd") or {}).get("h24") or 0)
        except (TypeError, ValueError):
            return False
        return reserve >= self.alive["reserve_in_usd_min"] and volume >= self.alive["h24_volume_usd_min"]

    def check_all(self) -> list[dict[str, Any]]:
        today = self.now.strftime("%Y-%m-%d")
        out = []
        for path in sorted(self.folder.glob("*.json")):
            cohort = json.loads(path.read_text())
            age = (self.now.date() - datetime.strptime(cohort["created_day"], "%Y-%m-%d").date()).days
            ident = {"file": path.name, "dex": cohort["dex"], "created_day": cohort["created_day"],
                     "by_age": {str(c["age_days"]): c for c in cohort["checks"].values()}}
            if age > FOLLOW_DAYS or today in cohort["checks"]:
                out.append({**ident, "age_days": age, **cohort["checks"].get(today, {})})
                continue
            listed = alive = 0
            try:
                addrs = cohort["addresses"]
                for i in range(0, len(addrs), MULTI_CHUNK):
                    if self.counter.calls >= self.counter.max_calls:
                        raise Budget(f"call budget {self.counter.max_calls} reached")
                    chunk = addrs[i:i + MULTI_CHUNK]
                    data = (self.counter.get(f"/networks/{self.network}/pools/multi/{','.join(chunk)}", {}) or {}).get("data") or []
                    self.counter.calls += 1
                    for row in data:
                        listed += 1
                        alive += self._alive(row.get("attributes") or {})
            except (RuntimeError, Budget) as exc:
                out.append({**ident, "age_days": age, "error": str(exc)})
                continue
            check = {"age_days": age, "sample": len(cohort["addresses"]), "listed": listed, "alive": alive,
                     "alive_pct": round(alive / len(cohort["addresses"]) * 100, 1) if cohort["addresses"] else None}
            cohort["checks"][today] = check
            path.write_text(json.dumps(cohort, indent=1) + "\n")
            ident["by_age"][str(age)] = check
            out.append({**ident, **check})
        return out


def collect(config: dict[str, Any], get: Get, rpc: Callable[[str], bool | None] | None, now: datetime,
            follow_dir: Path | None = None) -> dict[str, Any]:
    counter = Counter(get, int(config.get("max_calls_per_run", 20000)))
    follow = Follow(follow_dir, counter, config["network"], config["alive"], now) if follow_dir else None
    t0 = time.time()
    launchpads: list[dict[str, Any]] = []
    for dex in config["launchpads"]:
        entry: dict[str, Any] = {"dex": dex, "cohorts": [], "onchain_sample": None}
        sample_rows: list[dict[str, Any]] = []
        for days in config["cohorts_days"]:
            try:
                c = cohort(counter, config["network"], dex, days, int(config["cohort_window_hours"]),
                           int(config.get("step_hours", 4)), config["alive"])
                sample_rows += c.pop("_alive_rows")
                ids = c.pop("_all_ids")
                if days == 1 and follow is not None:
                    follow.start(dex, ids, c["created_hours_ago"])
                entry["cohorts"].append(c)
            except (RuntimeError, Budget) as exc:
                entry["cohorts"].append({"days": days, "pools": None, "alive": None, "alive_pct": None, "error": str(exc)})
        if rpc is not None:
            addrs = [a for a in (pool_address(r) for r in sample_rows) if a][:SAMPLE_PER_LAUNCHPAD]
            checks = {a: rpc(a) for a in addrs}
            entry["onchain_sample"] = {"checked": len([v for v in checks.values() if v is not None]),
                                       "exist": len([v for v in checks.values() if v]), "addresses": checks}
        launchpads.append(entry)
    followed = follow.check_all() if follow is not None else []
    return {
        "schema": 1,
        "followed": followed,
        "read_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "CoinGecko API, /onchain/pools/megafilter",
        "network": config["network"],
        "alive_rule": config["alive"],
        "cohort_window_hours": config["cohort_window_hours"],
        "calls": counter.calls,
        "seconds": round(time.time() - t0, 1),
        "launchpads": launchpads,
    }


def main() -> int:
    config = json.loads((ROOT / "config.json").read_text())
    rpc_url = os.environ.get("SOLANA_RPC_URL", "").strip()
    now = datetime.now(timezone.utc)
    data = ROOT / "data"
    result = collect(config, coingecko_get, (lambda a: rpc_exists(rpc_url, a)) if rpc_url else None, now,
                     follow_dir=data / "cohorts")
    data.mkdir(exist_ok=True)
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    (data / f"{now:%Y-%m-%d}.json").write_text(text)
    (data / "latest.json").write_text(text)
    print(json.dumps({"calls": result["calls"], "seconds": result["seconds"],
                      "counts": {lp["dex"]: [c.get("alive_pct") for c in lp["cohorts"]] for lp in result["launchpads"]}}))
    failed = [c for lp in result["launchpads"] for c in lp["cohorts"] if c.get("pools") is None]
    return 1 if failed and len(failed) == sum(len(lp["cohorts"]) for lp in result["launchpads"]) else 0


if __name__ == "__main__":
    sys.exit(main())
