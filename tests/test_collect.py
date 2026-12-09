import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import collect  # noqa: E402

CONFIG = {"network": "solana", "launchpads": ["pump-fun"], "cohorts_days": [7], "cohort_window_hours": 8,
          "step_hours": 4, "alive": {"reserve_in_usd_min": 1000, "h24_volume_usd_min": 1}, "max_calls_per_run": 100}
NOW = datetime(2026, 12, 9, 13, 0, tzinfo=timezone.utc)


def row(i):
    return {"id": f"solana_P{i}", "attributes": {"address": f"P{i}"}}


class Fake:
    """Two 4 h slices: 25 pools each (2 pages + empty), 3 alive each. One duplicate across pages."""

    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def __call__(self, path, params):
        self.calls.append(params)
        if self.fail:
            raise RuntimeError("HTTP 500 on /pools/megafilter")
        off = 0 if params["pool_created_hour_min"] == 168 else 100
        alive = "reserve_in_usd_min" in params
        pool = [row(off + i) for i in (range(3) if alive else range(25))]
        pages = [pool[:20], pool[19:]]  # P19 twice
        idx = params["page"] - 1
        return {"data": pages[idx] if idx < len(pages) else []}


class Collect(unittest.TestCase):
    def test_counts_unique_and_rate(self):
        out = collect.collect(CONFIG, Fake(), None, NOW)
        c = out["launchpads"][0]["cohorts"][0]
        self.assertEqual((c["pools"], c["alive"], c["alive_pct"]), (50, 6, 12.0))
        self.assertEqual(c["created_hours_ago"], [168, 176])
        self.assertEqual(out["read_at"], "2026-12-09T13:00:00Z")
        self.assertNotIn("_alive_rows", c)

    def test_failure_is_null_never_zero(self):
        c = collect.collect(CONFIG, Fake(fail=True), None, NOW)["launchpads"][0]["cohorts"][0]
        self.assertIsNone(c["pools"])
        self.assertIsNone(c["alive_pct"])
        self.assertIn("HTTP 500", c["error"])

    def test_budget_stops_paging(self):
        cfg = {**CONFIG, "max_calls_per_run": 2}
        c = collect.collect(cfg, Fake(), None, NOW)["launchpads"][0]["cohorts"][0]
        self.assertIsNone(c["pools"])
        self.assertIn("budget", c["error"])

    def test_onchain_sample(self):
        seen = []
        out = collect.collect(CONFIG, Fake(), lambda a: seen.append(a) or (None if a == "P1" else True), NOW)
        s = out["launchpads"][0]["onchain_sample"]
        self.assertEqual(len(seen), 5)
        self.assertEqual((s["checked"], s["exist"]), (4, 4))


if __name__ == "__main__":
    unittest.main()


class FollowTest(unittest.TestCase):
    def test_start_and_check(self):
        import tempfile
        from datetime import timedelta

        def get(path, params):
            if path.startswith("/networks/solana/pools/multi/"):
                addrs = path.rsplit("/", 1)[1].split(",")
                # every second pool listed, every fourth alive
                return {"data": [{"attributes": {"reserve_in_usd": "5000" if i % 4 == 0 else "10",
                                                 "volume_usd": {"h24": "3"}}} for i, a in enumerate(addrs) if i % 2 == 0]}
            return {"data": []}

        with tempfile.TemporaryDirectory() as tmp:
            counter = collect.Counter(get, 1000)
            f = collect.Follow(Path(tmp), counter, "solana", CONFIG["alive"], NOW)
            f.start("pump-fun", [f"solana_P{i}" for i in range(60)], [24, 48])
            f.start("pump-fun", [f"solana_X{i}" for i in range(60)], [24, 48])  # same day: kept, not replaced
            out = f.check_all()
            self.assertEqual(len(out), 1)
            self.assertEqual((out[0]["sample"], out[0]["listed"], out[0]["alive"], out[0]["age_days"]), (60, 30, 16, 1))
            self.assertEqual(counter.calls, 2)
            again = collect.Follow(Path(tmp), counter, "solana", CONFIG["alive"], NOW).check_all()
            self.assertEqual(counter.calls, 2)  # one check per day
            self.assertEqual((again[0]["dex"], again[0]["created_day"], again[0]["alive"]), ("pump-fun", "2026-12-08", 16))
            self.assertEqual(again[0]["by_age"]["1"]["alive"], 16)
            later = collect.Follow(Path(tmp), counter, "solana", CONFIG["alive"], NOW + timedelta(days=1)).check_all()
            self.assertEqual(later[0]["age_days"], 2)
