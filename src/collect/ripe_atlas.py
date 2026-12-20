"""Download RIPE Atlas probes in KG/KZ/UZ/TJ and their ping results to root servers.

No API key is needed: probe metadata and built-in measurement results are public.
Raw responses are saved unchanged under data/raw/ripe/ (results gzipped to save space:
about 100 probes x 360 pings a day x 3 targets x 28 days is over 1 GB as plain JSON).
"""
from datetime import datetime, timedelta, timezone

from src import config
from src.collect.http import cached_json

API = "https://atlas.ripe.net/api/v2"


def fetch_probes():
    """Connected probes (status=1) per country. Returns a list of probe dicts."""
    probes = []
    for cc in config.COUNTRIES:
        path = config.RAW_DIR / "ripe" / f"probes_{cc}.json"
        data = cached_json(path, f"{API}/probes/", params={"country_code": cc, "status": 1, "page_size": 500})
        print(f"  {cc}: {data['count']} connected probes")
        probes.extend(data["results"])
    return probes


def fetch_results(probe_ids, days_back=config.DAYS_BACK):
    """Ping results, one file per measurement per day (small files = easy retries and caching)."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    ids = ",".join(str(p) for p in sorted(probe_ids))
    for msm_id in config.MEASUREMENTS:
        for d in range(days_back, 0, -1):
            start = today - timedelta(days=d)
            stop = start + timedelta(days=1) - timedelta(seconds=1)
            path = config.RAW_DIR / "ripe" / "results" / f"{msm_id}_{start:%Y-%m-%d}.json.gz"
            if path.exists():
                continue
            params = {"start": start.strftime("%Y-%m-%dT%H:%M:%S"), "stop": stop.strftime("%Y-%m-%dT%H:%M:%S"),
                      "probe_ids": ids, "format": "json"}
            data = cached_json(path, f"{API}/measurements/{msm_id}/results/", params=params, pause=1.0)
            print(f"  msm {msm_id} {start:%Y-%m-%d}: {len(data)} results")


def main():
    print("RIPE Atlas probes")
    probes = fetch_probes()
    print(f"RIPE Atlas results for {len(probes)} probes, {config.DAYS_BACK} days")
    fetch_results([p["id"] for p in probes])


if __name__ == "__main__":
    main()
