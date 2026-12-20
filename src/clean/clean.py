"""Turn raw API files into clean, analysis-ready tables (CSV files in data/clean/).

Rules, in order (row counts before/after each rule go to docs/results/cleaning_log.md):
  1. Flatten the nested ping JSON: one row per ping result, RTTs kept as a list.
  2. Drop exact duplicates of (probe, measurement, timestamp).
  3. Drop results with nothing sent (sent == 0).
  4. Timeouts ({"x": "*"}) and errors count as LOST packets, never as RTT values.
  5. Drop impossible RTTs (<= 0 ms or > 5000 ms).
  6. Convert Unix timestamps to UTC and aggregate per probe, target and hour:
     median RTT, 95th percentile RTT, jitter (std of RTTs in the hour), loss %.
  7. Drop probe/target series with less than 70% of the hours present (MIN_COVERAGE).

Run: python -m src.clean.clean
"""
import gzip
import json

import numpy as np
import pandas as pd

from src import config
from src.utils import md_table
from src.collect.http import read_json

LOG = []


def log(rule, before, after):
    LOG.append({"rule": rule, "rows_before": before, "rows_after": after, "removed": before - after})
    print(f"  {rule}: {before:,} -> {after:,}")


# ---------- probes ---------------------------------------------------------------------
def load_probes():
    rows = []
    for cc in config.COUNTRIES:
        path = config.RAW_DIR / "ripe" / f"probes_{cc}.json"
        for p in read_json(path)["results"]:
            lon, lat = (p.get("geometry") or {}).get("coordinates", [None, None])
            rows.append(dict(probe_id=p["id"], asn=p.get("asn_v4"), country_code=p["country_code"],
                             lat=lat, lon=lon, is_anchor=bool(p.get("is_anchor")), address_v4=p.get("address_v4")))
    df = pd.DataFrame(rows).drop_duplicates("probe_id")
    before = len(df)
    df = df[df["asn"].notna()].copy()          # a probe without an IPv4 ASN cannot be linked to an ISP
    log("probes: drop probes without asn_v4", before, len(df))
    df["asn"] = df["asn"].astype(int)
    return df


# ---------- ping results -----------------------------------------------------------------
def flatten_file(path, probe_ids):
    """Rule 1 + 3 + 4 + 5 for one raw file. Returns one row per result with its RTT list."""
    rows = []
    for r in read_json(path):
        if r.get("prb_id") not in probe_ids:
            continue
        packets = r.get("result") or []
        # A reply marked "dup" is a duplicate answer to a packet already counted: skip it,
        # otherwise received could exceed sent and loss would go negative.
        rtts = [x["rtt"] for x in packets if isinstance(x, dict) and "rtt" in x and "dup" not in x]
        sent = r.get("sent", len(packets))
        rows.append(dict(probe_id=r["prb_id"], msm_id=r["msm_id"], dst_addr=r.get("dst_addr"),
                         timestamp=r["timestamp"], sent=sent, rtts=rtts))
    return pd.DataFrame(rows)


def hourly_from_results(df):
    """Rule 6: per probe, target and UTC hour."""
    df = df.copy()
    df["ts"] = pd.to_datetime(df["timestamp"], unit="s", utc=True).dt.floor("h")
    df["rcvd"] = df["rtts"].str.len()
    loss = df.groupby(["probe_id", "msm_id", "ts"]).agg(sent=("sent", "sum"), rcvd=("rcvd", "sum"),
                                                        n_results=("timestamp", "size"))
    packets = df[["probe_id", "msm_id", "ts", "rtts"]].explode("rtts").dropna(subset=["rtts"])
    packets["rtt"] = packets["rtts"].astype(float)
    stats = packets.groupby(["probe_id", "msm_id", "ts"])["rtt"].agg(
        median_rtt="median", p95_rtt=lambda s: s.quantile(0.95), jitter="std")
    out = loss.join(stats, how="left").reset_index()
    out["loss_pct"] = 100 * (1 - out["rcvd"] / out["sent"])
    return out[["probe_id", "msm_id", "ts", "median_rtt", "p95_rtt", "jitter", "loss_pct", "n_results"]]


def load_results(probes):
    probe_ids = set(probes["probe_id"])
    files = sorted((config.RAW_DIR / "ripe" / "results").glob("*.json*"))
    counts = dict(raw=0, dedup=0, sent=0, rtt_ok=0, pk_before=0, pk_after=0)
    hourly, targets = [], []
    for f in files:
        df = flatten_file(f, probe_ids)
        if df.empty:
            continue
        counts["raw"] += len(df)
        df = df.drop_duplicates(["probe_id", "msm_id", "timestamp"])            # rule 2
        counts["dedup"] += len(df)
        df = df[df["sent"] > 0]                                                   # rule 3
        counts["sent"] += len(df)
        counts["pk_before"] += int(df["rtts"].str.len().sum())
        df["rtts"] = df["rtts"].apply(lambda xs: [x for x in xs if 0 < x <= 5000])  # rule 5 (packet level)
        counts["pk_after"] += int(df["rtts"].str.len().sum())
        counts["rtt_ok"] += len(df)
        targets.append(df.groupby("msm_id")["dst_addr"].agg(lambda s: s.mode().iat[0]))
        hourly.append(hourly_from_results(df))
    log("results: raw ping results (flattened)", counts["raw"], counts["raw"])
    log("results: drop duplicate (probe, msm, timestamp)", counts["raw"], counts["dedup"])
    log("results: drop results with sent == 0", counts["dedup"], counts["sent"])
    log("packets: drop impossible RTTs (<=0 or >5000 ms)", counts["pk_before"], counts["pk_after"])
    h = pd.concat(hourly, ignore_index=True)
    # A day file boundary never splits an hour, but aggregate again to be safe.
    h = h.groupby(["probe_id", "msm_id", "ts"], as_index=False).agg(
        median_rtt=("median_rtt", "median"), p95_rtt=("p95_rtt", "max"), jitter=("jitter", "mean"),
        loss_pct=("loss_pct", "mean"), n_results=("n_results", "sum"))
    log("results -> hourly rows (probe, msm, hour)", counts["rtt_ok"], len(h))
    dst = pd.concat(targets).groupby(level=0).agg(lambda s: s.mode().iat[0])
    return h, dst


def coverage_filter(h):
    """Rule 7."""
    total_hours = h["ts"].nunique()
    cov = h.groupby(["probe_id", "msm_id"])["ts"].nunique() / total_hours
    keep = cov[cov >= config.MIN_COVERAGE].index
    before = len(h)
    h = h.set_index(["probe_id", "msm_id"]).loc[lambda d: d.index.isin(keep)].reset_index()
    log(f"hourly: drop series with < {config.MIN_COVERAGE:.0%} of hours", before, len(h))
    cov.rename("coverage").reset_index().to_csv(config.CLEAN_DIR / "coverage.csv", index=False)
    return h


# ---------- iptoasn ---------------------------------------------------------------------------
def ip_to_int(ip):
    a, b, c, d = map(int, ip.split("."))
    return (a << 24) + (b << 16) + (c << 8) + d


def load_iptoasn():
    df = pd.read_csv(config.RAW_DIR / "iptoasn" / "ip2asn-v4.tsv.gz", sep="\t", header=None,
                     names=["range_start", "range_end", "asn", "country_code", "as_description"],
                     dtype={"country_code": str}, keep_default_na=False)
    df["start_int"] = df["range_start"].map(ip_to_int)
    df["end_int"] = df["range_end"].map(ip_to_int)
    return df.sort_values("start_int").reset_index(drop=True)


def lookup(ipt, ip):
    """Binary search: the range whose start <= ip <= end. Returns a row or None."""
    if not isinstance(ip, str) or ip.count(".") != 3:
        return None
    n = ip_to_int(ip)
    i = np.searchsorted(ipt["start_int"].values, n, side="right") - 1
    if i >= 0 and ipt.at[i, "end_int"] >= n and ipt.at[i, "asn"] != 0:
        return ipt.iloc[i]
    return None


# ---------- PeeringDB ---------------------------------------------------------------------
def load_pdb(kind):
    rows = []
    for f in sorted((config.RAW_DIR / "peeringdb").glob(f"{kind}_*.json")):
        rows.extend(read_json(f)["data"])
    return pd.DataFrame(rows)


def build_asns(probes, ipt):
    net = load_pdb("net")
    links = load_pdb("netixlan")
    ix = load_pdb("ix")
    names_ipt = ipt[ipt["asn"] != 0].drop_duplicates("asn").set_index("asn")["as_description"]
    asns = probes.groupby("asn")["country_code"].agg(lambda s: s.mode().iat[0]).rename("country_code").reset_index()
    pdb = net.set_index("asn") if not net.empty else pd.DataFrame(columns=["name", "info_type"])
    asns["in_peeringdb"] = asns["asn"].isin(pdb.index)
    asns["name"] = asns["asn"].map(pdb["name"]) if not net.empty else None
    asns["name_source"] = np.where(asns["name"].notna(), "peeringdb", None)
    fallback = asns["asn"].map(names_ipt)
    mask = asns["name"].isna() & fallback.notna()
    asns.loc[mask, "name"] = fallback[mask]
    asns.loc[mask, "name_source"] = "iptoasn"
    asns["name"] = asns["name"].fillna("AS" + asns["asn"].astype(str))
    asns["name_source"] = asns["name_source"].fillna("asn_only")
    asns["info_type"] = asns["asn"].map(pdb["info_type"]) if not net.empty else None
    # IXP count: a number only when the ISP is in PeeringDB. Missing from PeeringDB = UNKNOWN (NULL), not 0.
    ix_count = links.groupby("asn")["ix_id"].nunique() if not links.empty else pd.Series(dtype=int)
    asns["ixp_count"] = np.where(asns["in_peeringdb"], asns["asn"].map(ix_count).fillna(0), np.nan)
    asn_ixp = links[links["asn"].isin(asns["asn"])][["asn", "ix_id"]].drop_duplicates() if not links.empty \
        else pd.DataFrame(columns=["asn", "ix_id"])
    ixps = ix[["id", "name", "city", "country"]].rename(columns={"id": "ix_id", "country": "country_code"}) \
        if not ix.empty else pd.DataFrame(columns=["ix_id", "name", "city", "country_code"])
    ixps = ixps[ixps["ix_id"].isin(asn_ixp["ix_id"])]
    return asns, ixps, asn_ixp


def main():
    config.CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Cleaning raw data from {config.RAW_DIR}")
    probes = load_probes()
    ipt = load_iptoasn()

    # Cross-check: does iptoasn agree with RIPE about each probe's ASN? (only public addresses)
    checked = probes["address_v4"].map(lambda ip: lookup(ipt, ip))
    agree = sum(1 for r, a in zip(checked, probes["asn"]) if r is not None and r["asn"] == a)
    n_checked = sum(1 for r in checked if r is not None)
    print(f"  probe ASN check: iptoasn agrees for {agree}/{n_checked} probes with a known address")
    LOG.append({"rule": "check: iptoasn ASN == RIPE ASN (probes with address)", "rows_before": n_checked,
                "rows_after": agree, "removed": 0})

    hourly, dst = load_results(probes)
    hourly = coverage_filter(hourly)

    probes = probes[probes["probe_id"].isin(hourly["probe_id"])]
    asns, ixps, asn_ixp = build_asns(probes, ipt)
    targets = pd.DataFrame({"msm_id": list(config.MEASUREMENTS), "name": list(config.MEASUREMENTS.values())})
    targets["dst_addr"] = targets["msm_id"].map(dst)
    t_info = targets["dst_addr"].map(lambda ip: lookup(ipt, ip))
    targets["asn"] = [r["asn"] if r is not None else None for r in t_info]
    targets["country_code"] = [r["country_code"] if r is not None else None for r in t_info]
    targets = targets[targets["msm_id"].isin(hourly["msm_id"])]
    countries = pd.DataFrame({"country_code": list(config.COUNTRIES), "name": list(config.COUNTRIES.values())})

    probes.drop(columns=["address_v4"]).to_csv(config.CLEAN_DIR / "probes.csv", index=False)
    hourly.to_csv(config.CLEAN_DIR / "ping_hourly.csv.gz", index=False)
    asns.to_csv(config.CLEAN_DIR / "asns.csv", index=False)
    ixps.to_csv(config.CLEAN_DIR / "ixps.csv", index=False)
    asn_ixp.to_csv(config.CLEAN_DIR / "asn_ixp.csv", index=False)
    targets.to_csv(config.CLEAN_DIR / "targets.csv", index=False)
    countries.to_csv(config.CLEAN_DIR / "countries.csv", index=False)

    log_df = pd.DataFrame(LOG)
    log_df.to_csv(config.CLEAN_DIR / "cleaning_log.csv", index=False)
    (config.RESULTS_DIR / "cleaning_log.md").write_text(
        f"# Cleaning log\n\nSource folder: `{config.RAW_DIR.relative_to(config.ROOT)}`\n\n" + md_table(log_df))
    print(f"Clean tables in {config.CLEAN_DIR}: {len(probes)} probes, {asns.shape[0]} ASNs, {len(hourly):,} hourly rows")


if __name__ == "__main__":
    main()
