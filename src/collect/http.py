"""Small HTTP helper: one shared session, retries, polite pauses, and a file cache.

If the target file already exists we do not download it again. That is our cache:
re-running the collector is cheap and never hammers the APIs.
"""
import gzip
import json
import time
from pathlib import Path

import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "student-project-internet-health-monitor/1.0"


def get_json(url, params=None, pause=1.0, retries=4):
    """GET a URL and return parsed JSON. Waits `pause` seconds after each call (rate limits)."""
    for attempt in range(retries):
        try:
            resp = SESSION.get(url, params=params, timeout=300)
        except requests.exceptions.RequestException as e:   # timeout or dropped connection: wait and retry
            wait = 30 * (attempt + 1)
            print(f"  network error ({type(e).__name__}), retrying in {wait}s")
            time.sleep(wait)
            continue
        if resp.status_code == 429:            # "too many requests": back off and try again
            wait = 30 * (attempt + 1)
            print(f"  429 rate limited, sleeping {wait}s")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        time.sleep(pause)
        return resp.json()
    raise RuntimeError(f"Gave up after {retries} tries: {url}")


def cached_json(path: Path, url, params=None, pause=1.0):
    """Return JSON from `path` if it exists, otherwise download it and save it unchanged."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return read_json(path)
    data = get_json(url, params=params, pause=pause)
    write_json(path, data)
    return data


def read_json(path: Path):
    """Read .json or .json.gz (ping results are gzipped: about 10x smaller, content unchanged)."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as f:
            return json.load(f)
    return json.loads(path.read_text())


def write_json(path: Path, data):
    if path.suffix == ".gz":
        with gzip.open(path, "wt") as f:
            json.dump(data, f)
    else:
        path.write_text(json.dumps(data))
