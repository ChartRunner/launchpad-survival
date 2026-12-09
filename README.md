# Launchpad Survival · Solana

How long do pools that launch on Solana launchpads live? Every day this repo counts the pools that launched 1, 7 and
30 days ago on each launchpad, and how many of them still have liquidity and trading today. The page shows the
survival rate per launchpad and one sentence you can share.

Built for the Superteam × CoinGecko **Long Tail** hackathon, track _Analytics, Data & Media_. New project, started
9 December 2026.

- Live page: https://launchpad-survival-ashy.vercel.app
- Demo video: `[link]`

## Setup

```bash
cp .env.example .env              # set COINGECKO_API_KEY (Analyst plan needed for the pools megafilter)
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/collect.py         # writes data/YYYY-MM-DD.json
python -m http.server 8000        # open http://localhost:8000
```

## How Coingecko API is used

| What | Endpoint | Where |
| --- | --- | --- |
| Pools per launchpad and age cohort | `/onchain/pools/megafilter?networks=solana&dexes=…&pool_created_hour_min/max` | `scripts/collect.py` |
| Pools still alive | same, with `reserve_in_usd_min` and `h24_volume_usd_min` | `scripts/collect.py` |
| Example pool charts | `/onchain/networks/solana/pools/{address}/ohlcv/day` | `scripts/collect.py` |

Every number on the page shows its source and the time it was read. A missing count shows as a dash, never as zero.

## How Solana is used

All data is Solana on-chain data. Each day five pools per launchpad are checked directly on Solana (`getAccountInfo`
over a public RPC) to confirm the pool account exists; the page marks the sample as checked on-chain.

## Method

![Desktop: day-1 survival per launchpad, followed cohorts, share text](docs/screenshot-desktop.png)

![Phone](docs/screenshot-mobile.png)

Screenshots of the live page with the data in `data/latest.json` (cohort launched 8 Dec 2026, read 9 Dec 2026 15:15 UTC).

"Alive" = liquidity ≥ $1,000 and 24 h volume > 0 (`config.json`).

Data by CoinGecko API.
