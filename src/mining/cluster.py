"""Mining task 2: group ISPs (ASNs) by how their internet behaves.

Features per ISP: typical latency, p95 latency, jitter, packet loss, IXP count.
Baseline:  "group by country" (does geography alone explain the groups?)
Models:    KMeans (k chosen by silhouette, k = 2..6) and DBSCAN (eps from the k-distance curve)
Metrics:   silhouette (higher is better, -1..1) and Davies-Bouldin (lower is better)
If there are fewer than MIN_ASNS_FOR_ASN_CLUSTERING ISPs, we cluster probes instead.

Note on IXP count: unknown (ISP not in PeeringDB) is stored as NULL in the database. KMeans needs a
number, so here unknown becomes 0 AND we add an `in_peeringdb` 0/1 column, so the model can still
tell "0 IXPs" from "unknown".
Run: python -m src.mining.cluster
"""
import json

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from src import config
from src.mining.data import engine, load_hourly, replace_table
from src.utils import md_table

FEATURES = ["log_median_rtt", "log_p95_rtt", "jitter", "loss_pct", "ixp_count", "in_peeringdb"]


def unit_features(df, asns, unit):
    key = "asn" if unit == "asn" else "probe_id"
    f = df.groupby(key).agg(median_rtt=("median_rtt", "median"), p95_rtt=("p95_rtt", "median"),
                            jitter=("jitter", "mean"), loss_pct=("loss_pct", "mean"),
                            country_code=("country_code", "first"), asn=("asn", "first"))
    f = f.drop(columns="asn") if key == "asn" else f
    f = f.reset_index().rename(columns={key: "unit_id"})
    a = asns.set_index("asn")
    asn_of = f["unit_id"] if key == "asn" else df.groupby("probe_id")["asn"].first().loc[f["unit_id"]].values
    f["in_peeringdb"] = a.loc[asn_of, "in_peeringdb"].astype(int).values
    f["ixp_count"] = a.loc[asn_of, "ixp_count"].fillna(0).values
    f["log_median_rtt"] = np.log(f["median_rtt"])        # latency is skewed: log makes 30 vs 60 ms
    f["log_p95_rtt"] = np.log(f["p95_rtt"])              # count as much as 100 vs 200 ms
    return f


def metrics(X, labels):
    mask = labels != -1                                  # DBSCAN noise points are not a cluster
    if len(set(labels[mask])) < 2:
        return {"silhouette": None, "davies_bouldin": None, "clusters": int(len(set(labels[mask]))),
                "noise_points": int((~mask).sum())}
    return {"silhouette": float(silhouette_score(X[mask], labels[mask])),
            "davies_bouldin": float(davies_bouldin_score(X[mask], labels[mask])),
            "clusters": int(len(set(labels[mask]))), "noise_points": int((~mask).sum())}


def describe(f, labels):
    """Plain-words label for each cluster, compared with the overall median."""
    overall = f[["median_rtt", "jitter", "loss_pct"]].median()
    text_by_cluster = {}
    for c in sorted(set(labels)):
        if c == -1:
            text_by_cluster[c] = "noise: does not fit any group"
            continue
        m = f.loc[labels == c, ["median_rtt", "jitter", "loss_pct", "ixp_count"]].median()
        words = ["fast" if m.median_rtt < 0.8 * overall.median_rtt else
                 "slow" if m.median_rtt > 1.25 * overall.median_rtt else "average speed",
                 "stable" if m.jitter < overall.jitter else "unstable",
                 "low loss" if m.loss_pct <= overall.loss_pct else "high loss"]
        text_by_cluster[c] = (f"{', '.join(words)} (median {m.median_rtt:.0f} ms, jitter {m.jitter:.1f} ms, "
                              f"loss {m.loss_pct:.1f}%, IXPs {m.ixp_count:.0f}, n={int((labels == c).sum())})")
    return text_by_cluster


def main():
    df = load_hourly()
    with engine().connect() as conn:
        asns = pd.read_sql(text("SELECT * FROM asns"), conn)
    unit = "asn" if asns["asn"].nunique() >= config.MIN_ASNS_FOR_ASN_CLUSTERING else "probe"
    f = unit_features(df, asns, unit)
    X = StandardScaler().fit_transform(f[FEATURES])     # distances need features on the same scale

    results = {"unit": unit, "n_units": int(len(f))}

    # Baseline: the country is the cluster
    country_labels = f["country_code"].astype("category").cat.codes.values
    results["country_baseline"] = metrics(X, country_labels)

    # KMeans: try k = 2..6, keep the best silhouette
    tries = {}
    for k in range(2, min(7, len(f))):
        lab = KMeans(n_clusters=k, n_init=20, random_state=config.RANDOM_STATE).fit_predict(X)
        tries[k] = silhouette_score(X, lab)
    best_k = max(tries, key=tries.get)
    km_labels = KMeans(n_clusters=best_k, n_init=20, random_state=config.RANDOM_STATE).fit_predict(X)
    results["kmeans"] = {"k": best_k, "silhouette_by_k": {str(k): float(v) for k, v in tries.items()},
                         **metrics(X, km_labels)}

    # DBSCAN: eps = 75th percentile of each point's distance to its min_samples-th neighbour (k-distance heuristic)
    min_samples = 3
    dist, _ = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)
    eps = float(np.percentile(dist[:, -1], 75))
    db_labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(X)
    results["dbscan"] = {"eps": eps, "min_samples": min_samples, **metrics(X, db_labels)}

    # Save to the database for the app
    rows = []
    for method, labels in [("kmeans", km_labels), ("dbscan", db_labels), ("country_baseline", country_labels)]:
        desc = describe(f, labels) if method != "country_baseline" else \
            {i: c for i, c in enumerate(f["country_code"].astype("category").cat.categories)}
        rows.append(pd.DataFrame({"unit_id": f["unit_id"].astype(int), "unit_type": unit, "method": method,
                                  "cluster": labels.astype(int), "description": [desc[l] for l in labels]}))
    replace_table(pd.concat(rows), "asn_clusters")
    f.assign(kmeans=km_labels, dbscan=db_labels).to_csv(config.RESULTS_DIR / "cluster_units.csv", index=False)

    table = pd.DataFrame([{"method": m, **{k: results[m].get(k) for k in ["clusters", "silhouette",
                                                                            "davies_bouldin", "noise_points"]}}
                          for m in ["country_baseline", "kmeans", "dbscan"]])
    descs = describe(f, km_labels)
    (config.RESULTS_DIR / "cluster.json").write_text(json.dumps(results, indent=2))
    (config.RESULTS_DIR / "cluster.md").write_text(
        f"# Clustering results\n\nUnit: {unit} ({len(f)} units). KMeans best k = {best_k}. "
        f"DBSCAN eps = {eps:.2f}, min_samples = {min_samples}.\n\n{md_table(table, '{:.3f}')}\n\n"
        "## KMeans clusters in plain words\n\n" + "\n".join(f"- Cluster {c}: {d}" for c, d in descs.items()) + "\n")
    print(table.to_string(index=False))
    for c, d in descs.items():
        print(f"  cluster {c}: {d}")


if __name__ == "__main__":
    main()
