# Launchpad Survival · Solana

How many pools that launch on a Solana launchpad are still alive one day later? Every day this repo takes up to 1,000
pools per launchpad from the previous day's launches and checks the same pools again each day, for 30 days. The page
shows the day-1 survival rate per launchpad for the newest cohort, the oldest cohort as it ages, and one sentence you
can share.

Built for the Superteam × CoinGecko **Long Tail** hackathon, track _Analytics, Data & Media_. New project, started
9 December 2026.

- Live page: https://launchpad-survival-ashy.vercel.app
- Demo video: https://www.youtube.com/watch?v=P5IVj0hUx6s

## Setup

Python 3.10 or newer, standard library only (nothing to `pip install`).

```bash
export COINGECKO_API_KEY=…          # Analyst plan or higher: the pools megafilter needs it
export COINGECKO_KEY_TYPE=pro       # or demo
export SOLANA_RPC_URL=https://api.mainnet-beta.solana.com   # optional: the on-chain sample check
python3 scripts/collect.py          # writes data/YYYY-MM-DD.json, data/latest.json, data/cohorts/
python3 -m unittest discover -s tests
python3 -m http.server 8000         # open http://localhost:8000
```

`.env.example` lists the same names. The script reads them from the environment, not from a file. A scheduled GitHub
Action (`.github/workflows/collect.yml`) runs it once a day with the repo secret and commits `data/` back to `main`.

## How Coingecko API is used

| What | Endpoint | Where |
| --- | --- | --- |
| Pools per launchpad and 24-hour launch window (1, 7 and 30 days ago) | `/onchain/pools/megafilter?networks=solana&dexes=…&pool_created_hour_min/max&sort=pool_created_at_desc` | `scripts/collect.py`, `cohort()` |
| Of those, the ones that look alive | same, with `reserve_in_usd_min` and `h24_volume_usd_min` | `scripts/collect.py`, `cohort()` |
| The followed sample, checked again every day | `/onchain/networks/solana/pools/multi/{addresses}` (30 per call) | `scripts/collect.py`, `Follow.check_all()` |

Every number on the page shows its source and the time it was read. A count that could not be read is `null` with
the reason and shows as a dash, never as zero.

## How Solana is used

All data is Solana on-chain data. Each day five pools per launchpad are checked directly on Solana (`getAccountInfo`
over a public RPC) to confirm the pool account exists; the page marks the sample as checked on-chain.

## Method

- **Cohort.** On each run, the pools created 24 to 48 hours earlier are read from the megafilter. Up to 1,000 of them
  per launchpad are drawn with a fixed seed and stored in `data/cohorts/` (all of them when there are fewer, as for
  Raydium LaunchLab). The page names a cohort by the day its 24-hour window ends.
- **Alive** = liquidity ≥ $1,000 and 24 h volume ≥ $1 (`config.json`). A pool that the multi endpoint no longer
  returns, or that comes back without liquidity or volume, counts as not alive.
- **Day 1, 7, 30.** The same addresses are checked again on each run. Day 7 and Day 30 show the date the value comes
  until it is there.
- **Why not just count today's listings?** CoinGecko stops listing dead pools, so counting what is still listed for a
  launch day a week or a month ago finds far too few pools and makes the survival rate look far too high. The page
  shows those listed counts only for context, under "Why not count the pools CoinGecko still lists?".

The page reads `data/latest.json`, so it shows the newest run. The screenshots below are the page with the run of
13 Dec 2026, 21:54 UTC (cohort of 12 Dec 2026; oldest followed cohort 8 Dec 2026).

![Desktop: day-1 survival per launchpad, followed cohorts, share text](docs/screenshot-desktop.png)

![Phone](docs/screenshot-mobile.png)

## Limits

- **Young data.** The first cohorts were drawn on 8 December 2026, so Day 7 and Day 30 fill in only as those cohorts
  reach that age; until then the page shows the date instead of a number.
- **A sample, not every pool.** Up to 1,000 pools per launchpad and day, drawn with a fixed seed. Raydium LaunchLab
  often launches fewer, so its sample is all of them and smaller.
- **One simple rule for "alive".** Liquidity ≥ $1,000 and 24 h volume ≥ $1 (`config.json`). A pool with enough liquidity
  and a single small trade in 24 h counts as alive.
- **CoinGecko's view only.** Pools and values are what CoinGecko's on-chain API returns; a pool it never indexed is not
  in the sample.
- **Solana only**, four launchpads: Pump.fun, PumpSwap, Raydium LaunchLab, Meteora DBC. Not a recommendation.

## Inside ChartRunner

The same numbers inside [ChartRunner](https://app.chartrunner.xyz)'s radar (switch `launch_survival`, on in production
since 9 December 2026). Every launch card carries its launchpad's day-1 survival rate; a tap opens the table. Taken on
14 December 2026 at 20:11 UTC as a guest without login, build `V0.1.0+9a9f513d` (shown in the footer), with the run of
13 Dec 2026, 21:54 UTC: the same day-1 figures as the page (cohort of 12 Dec 2026). Token names on the cards are whatever was launching then, not picks.

![ChartRunner Radar → Launches: each card carries "PUMP.FUN · 6.5% SURVIVE DAY 1"](docs/inside-chartrunner/a-launch-card-survival-label.jpg)

![ChartRunner: Launchpad survival sheet with day 1, 7 and 30 per launchpad](docs/inside-chartrunner/b-launchpad-survival-sheet.jpg)

Data by CoinGecko API.
