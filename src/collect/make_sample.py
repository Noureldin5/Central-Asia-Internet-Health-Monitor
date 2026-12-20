"""Make PRACTICE data in exactly the same raw formats as the real APIs.

Why: so the whole pipeline (clean -> database -> mining -> app) can be built and tested
before / without internet access to RIPE Atlas, PeeringDB and iptoasn.

THIS IS NOT REAL DATA. ASNs are from the private range 64512-65534, probe IPs are from the
documentation range 198.51.100.0/24, and ISP names start with "Sample". Never report results
computed on it. Ground truth for the injected anomalies is saved so the anomaly detectors
can be sanity-checked.

Run: python -m src.collect.make_sample   (writes data/raw_sample/)
"""
import gzip
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from src import config

OUT = config.ROOT / "data" / "raw_sample"
STEP = 240             # one ping result every 4 min, like the real built-in measurements
DAYS = 28
TARGET_IPS = {1001: "193.0.14.129", 1004: "192.5.5.241", 1008: "199.7.83.42"}

# (country, base RTT ms, evening extra ms, noise ms, loss %) per sample ISP
ISPS = [
    ("KG", 45, 8, 2, 0.3), ("KG", 70, 20, 9, 2.5), ("KG", 55, 5, 3, 0.5), ("KG", 95, 25, 14, 5.0),
    ("KZ", 28, 4, 1.5, 0.2), ("KZ", 35, 6, 2, 0.4), ("KZ", 60, 18, 8, 2.0), ("KZ", 32, 5, 2, 0.3),
    ("KZ", 85, 22, 12, 4.0), ("KZ", 40, 7, 3, 0.6), ("KZ", 30, 3, 1.5, 0.1), ("KZ", 50, 10, 4, 1.0),
    ("UZ", 60, 12, 5, 1.0), ("UZ", 80, 25, 10, 3.5), ("UZ", 65, 10, 4, 0.8), ("UZ", 110, 30, 16, 6.0),
    ("TJ", 90, 20, 10, 3.0), ("TJ", 130, 35, 20, 7.0), ("TJ", 85, 15, 6, 1.5),
]
CITY = {"KG": (42.87, 74.59), "KZ": (43.24, 76.89), "UZ": (41.31, 69.24), "TJ": (38.56, 68.79)}


def main(seed=config.RANDOM_STATE):
    rng = np.random.default_rng(seed)
    random.seed(seed)
    (OUT / "ripe" / "results").mkdir(parents=True, exist_ok=True)
    (OUT / "peeringdb").mkdir(parents=True, exist_ok=True)
    (OUT / "iptoasn").mkdir(parents=True, exist_ok=True)

    # ---- ISPs and probes ---------------------------------------------------------------
    isps, probes, pid, ipn = [], [], 10001, 1
    for i, (cc, base, eve, noise, loss) in enumerate(ISPS):
        asn = 64512 + i
        isps.append(dict(asn=asn, cc=cc, base=base, eve=eve, noise=noise, loss=loss, ip_lo=ipn))
        for _ in range(int(rng.integers(1, 4))):            # 1-3 probes per ISP
            lat, lon = CITY[cc]
            probes.append(dict(id=pid, asn_v4=asn, asn_v6=None, country_code=cc,
                               address_v4=f"198.51.100.{ipn}", is_anchor=False, is_public=True,
                               description="sample probe (not real)",
                               geometry={"type": "Point", "coordinates": [round(lon + rng.normal(0, .3), 4),
                                                                          round(lat + rng.normal(0, .3), 4)]},
                               status={"id": 1, "name": "Connected"}, _isp=asn))
            pid += 1
            ipn += 1
        isps[-1]["ip_hi"] = ipn - 1
    for cc in config.COUNTRIES:
        res = [{k: v for k, v in p.items() if k != "_isp"} for p in probes if p["country_code"] == cc]
        (OUT / "ripe" / f"probes_{cc}.json").write_text(json.dumps({"count": len(res), "next": None,
                                                                    "previous": None, "results": res}))
    isp_by_asn = {s["asn"]: s for s in isps}

    # ---- special cases we want the pipeline to handle --------------------------------
    offline_probe = probes[3]["id"]           # offline 45% of the time -> removed by the coverage rule
    shift_probe = probes[0]["id"]             # +25 ms level shift on day 18 (like an anycast route change)
    truth = []                                # injected anomaly hours
    spikes = {}
    for p in random.sample(probes, 6):
        for _ in range(2):
            day, hour = int(rng.integers(2, DAYS)), int(rng.integers(0, 24))
            spikes[(p["id"], day, hour)] = float(rng.uniform(80, 200))

    # ---- ping results, one gzipped file per measurement per day ------------------------
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start0 = end - timedelta(days=DAYS)
    tgt_extra = {1001: 0, 1004: 6, 1008: 12}
    for msm, dst in TARGET_IPS.items():
        for d in range(DAYS):
            day_start = start0 + timedelta(days=d)
            out = []
            for p in probes:
                s = isp_by_asn[p["_isp"]]
                if p["id"] == offline_probe and (d % 9) < 4:
                    continue
                for t in range(int(day_start.timestamp()), int(day_start.timestamp()) + 86400, STEP):
                    ts = t + int(rng.integers(0, 60))
                    local_hour = (datetime.fromtimestamp(ts, timezone.utc).hour + 6) % 24
                    evening = s["eve"] * max(0.0, np.sin((local_hour - 13) / 10 * np.pi))
                    base = s["base"] + tgt_extra[msm] + evening + (25 if p["id"] == shift_probe and d >= 18 else 0)
                    spike = spikes.get((p["id"], d, datetime.fromtimestamp(ts, timezone.utc).hour), 0)
                    if spike and msm == 1001 and not any(x["probe_id"] == p["id"] and x["ts_hour"].startswith(
                            day_start.strftime("%Y-%m-%d")) and x["hour"] == datetime.fromtimestamp(ts, timezone.utc).hour
                            for x in truth):
                        truth.append(dict(probe_id=p["id"], hour=datetime.fromtimestamp(ts, timezone.utc).hour,
                                          ts_hour=datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:00:00")))
                    loss = s["loss"] / 100 + (0.3 if spike else 0)
                    result, rtts = [], []
                    for _ in range(3):
                        if rng.random() < loss:
                            result.append({"x": "*"})
                        else:
                            r = round(float(base + spike + abs(rng.normal(0, s["noise"]))), 3)
                            result.append({"rtt": r})
                            rtts.append(r)
                    out.append({"fw": 5080, "lts": int(rng.integers(5, 60)), "dst_name": config.MEASUREMENTS[msm],
                                "dst_addr": dst, "src_addr": p["address_v4"], "proto": "ICMP", "af": 4, "size": 48,
                                "result": result, "msm_id": msm, "prb_id": p["id"], "timestamp": ts,
                                "msm_name": "Ping", "from": p["address_v4"], "type": "ping", "group_id": msm,
                                "step": 240, "sent": 3, "rcvd": len(rtts),
                                "avg": round(float(np.mean(rtts)), 3) if rtts else -1,
                                "min": min(rtts) if rtts else -1, "max": max(rtts) if rtts else -1})
            out.extend(random.sample(out, 20))                      # duplicates the cleaning must remove
            with gzip.open(OUT / "ripe" / "results" / f"{msm}_{day_start:%Y-%m-%d}.json.gz", "wt") as f:
                json.dump(out, f)

    # ---- PeeringDB: about 70% of the ISPs have a record -------------------------------
    net, links, ixs = [], [], [
        {"id": 9001, "name": "Sample-IX Bishkek", "city": "Bishkek", "country": "KG"},
        {"id": 9002, "name": "Sample-IX Almaty", "city": "Almaty", "country": "KZ"},
        {"id": 9003, "name": "Sample-IX Tashkent", "city": "Tashkent", "country": "UZ"},
        {"id": 9004, "name": "Sample-IX Frankfurt", "city": "Frankfurt", "country": "DE"}]
    local_ix = {"KG": 9001, "KZ": 9002, "UZ": 9003, "TJ": None}
    lid = 1
    for s in isps:
        if rng.random() < 0.7:
            net.append({"id": 5000 + s["asn"] - 64512, "asn": s["asn"], "name": f"Sample ISP AS{s['asn']}",
                        "aka": "", "info_type": "Cable/DSL/ISP", "info_scope": "Regional"})
            good = s["loss"] < 1.5
            for ix in ([local_ix[s["cc"]]] if local_ix[s["cc"]] else []) + ([9004] if good else []):
                links.append({"id": lid, "ix_id": ix, "asn": s["asn"], "name": "", "speed": 10000})
                lid += 1
    (OUT / "peeringdb" / "net_0.json").write_text(json.dumps({"meta": {}, "data": net}))
    (OUT / "peeringdb" / "netixlan_0.json").write_text(json.dumps({"meta": {}, "data": links}))
    (OUT / "peeringdb" / "ix_0.json").write_text(json.dumps({"meta": {}, "data": ixs}))

    # ---- iptoasn: ranges for the sample probe IPs and the three root servers ---------
    rows = [("192.5.5.0", "192.5.5.255", 3557, "US", "ISC-AS - Internet Systems Consortium"),
            ("193.0.14.0", "193.0.14.255", 25152, "NL", "RIPE-NCC-K-ROOT"),
            ("198.51.100.0", "198.51.100.0", 0, "None", "Not routed")]
    for s in isps:
        rows.append((f"198.51.100.{s['ip_lo']}", f"198.51.100.{s['ip_hi']}", s["asn"], s["cc"],
                     f"SAMPLE-ISP-{s['asn']} sample network"))
    rows.append(("199.7.83.0", "199.7.83.255", 20144, "US", "ICANN-L-ROOT"))
    with gzip.open(OUT / "iptoasn" / "ip2asn-v4.tsv.gz", "wt") as f:
        for r in rows:
            f.write("\t".join(map(str, r)) + "\n")

    with open(OUT / "_truth_anomalies.csv", "w") as f:
        f.write("probe_id,ts_hour\n")
        for x in truth:
            f.write(f"{x['probe_id']},{x['ts_hour']}\n")
    print(f"Sample data written to {OUT}: {len(probes)} probes, {len(isps)} ISPs, {len(truth)} anomaly hours. NOT REAL DATA.")


if __name__ == "__main__":
    main()
