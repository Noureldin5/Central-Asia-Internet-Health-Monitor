"""Download PeeringDB records for the probes' ASNs: network (net), IXP links (netixlan), IXPs (ix).

Anonymous PeeringDB use is limited to 20 queries per minute, so we pause 3.5 s between
calls and ask for 20 ASNs per query (asn__in=...). Raw JSON goes to data/raw/peeringdb/.
"""
import json

from src import config
from src.collect.http import cached_json

API = "https://www.peeringdb.com/api"
PAUSE = 3.5  # seconds -> about 17 queries a minute, under the anonymous limit


def chunks(items, n):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def probe_asns():
    asns = set()
    for cc in config.COUNTRIES:
        data = json.loads((config.RAW_DIR / "ripe" / f"probes_{cc}.json").read_text())
        asns.update(p["asn_v4"] for p in data["results"] if p.get("asn_v4"))
    return sorted(asns)


def main():
    asns = probe_asns()
    print(f"PeeringDB: {len(asns)} ASNs")
    ix_ids = set()
    for i, batch in enumerate(chunks(asns, 20)):
        q = ",".join(map(str, batch))
        cached_json(config.RAW_DIR / "peeringdb" / f"net_{i}.json", f"{API}/net", {"asn__in": q}, PAUSE)
        links = cached_json(config.RAW_DIR / "peeringdb" / f"netixlan_{i}.json", f"{API}/netixlan", {"asn__in": q}, PAUSE)
        ix_ids.update(row["ix_id"] for row in links["data"])
    for i, batch in enumerate(chunks(sorted(ix_ids), 50)):
        cached_json(config.RAW_DIR / "peeringdb" / f"ix_{i}.json", f"{API}/ix",
                    {"id__in": ",".join(map(str, batch))}, PAUSE)
    print(f"  {len(ix_ids)} IXPs")


if __name__ == "__main__":
    main()
