"""Bonus mining task: find unusual hours (latency spikes, loss bursts).

Two methods, compared with each other:
  1. z-score rule: per probe/target series, flag an hour if latency or loss is more than 3 standard
     deviations above that series' normal level (loss must also be at least 10%).
  2. Isolation Forest on 3 features (latency deviation, jitter ratio, loss); we assume about 0.5% of
     hours are anomalies (contamination=0.005).
"Normal level" (mean, std) and the scaler / Isolation Forest are fitted on the TRAINING weeks only,
then applied to every hour, so the last week is judged by rules learned before it.
On the practice data we know where anomalies were injected, so we also report precision and recall.
Run: python -m src.mining.anomaly
"""
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from src import config
from src.mining.data import load_hourly, replace_table, split_time
from src.utils import md_table

Z = 3.0


def main():
    # Keep hours where EVERY packet was lost (median_rtt is NULL): a full outage is the most
    # important kind of unusual hour, so we must not drop it. Those rows are judged on loss only.
    df = load_hourly()
    split = split_time(df["ts"])
    train = df["ts"] < split

    # per-series "normal" level from the training weeks only
    stats = df[train].groupby(["probe_id", "msm_id"]).agg(
        rtt_mean=("median_rtt", "mean"), rtt_std=("median_rtt", "std"), loss_mean=("loss_pct", "mean"),
        loss_std=("loss_pct", "std"), jit_mean=("jitter", "mean"))
    df = df.join(stats, on=["probe_id", "msm_id"]).dropna(subset=["rtt_mean"])
    train = df["ts"] < split
    df["z_rtt"] = (df["median_rtt"] - df["rtt_mean"]) / df["rtt_std"].clip(lower=0.5)
    df["z_loss"] = (df["loss_pct"] - df["loss_mean"]) / df["loss_std"].clip(lower=1.0)
    # Loss needs a floor: with ~45 packets an hour, ONE lost packet is already 2.2%, which would be
    # "3 sigma" for a very clean ISP. So a loss hour must also be at least 10% to count.
    df["zscore_flag"] = (df["z_rtt"] > Z) | ((df["z_loss"] > Z) & (df["loss_pct"] >= 10))

    # Isolation Forest cannot take NaN. In a 100%-loss hour there is no RTT, so we set its latency
    # deviation and jitter ratio to 0 ("nothing known") and let loss_pct = 100 make it stand out.
    df["z_rtt"] = df["z_rtt"].fillna(0)
    df["jitter_ratio"] = df["jitter"].fillna(0) / df["jit_mean"].clip(lower=0.1)
    df["jitter_ratio"] = df["jitter_ratio"].fillna(0)
    feats = ["z_rtt", "jitter_ratio", "loss_pct"]
    scaler = StandardScaler().fit(df.loc[train, feats])                    # fit on train only
    iso = IsolationForest(n_estimators=300, contamination=0.005, random_state=config.RANDOM_STATE)
    iso.fit(scaler.transform(df.loc[train, feats]))
    df["iforest_score"] = -iso.score_samples(scaler.transform(df[feats]))  # higher = stranger
    df["iforest_flag"] = iso.predict(scaler.transform(df[feats])) == -1

    both = (df["zscore_flag"] & df["iforest_flag"]).sum()
    either = (df["zscore_flag"] | df["iforest_flag"]).sum()
    summary = {"hours_checked": int(len(df)), "zscore_flags": int(df["zscore_flag"].sum()),
               "iforest_flags": int(df["iforest_flag"].sum()), "flagged_by_both": int(both),
               "agreement_jaccard": float(both / either) if either else None}

    truth_file = config.RAW_DIR / "_truth_anomalies.csv"          # exists only for practice data
    if truth_file.exists():
        truth = pd.read_csv(truth_file)
        truth = set(zip(truth["probe_id"], pd.to_datetime(truth["ts_hour"], utc=True)))
        for m in ["zscore_flag", "iforest_flag"]:
            hit = df[df[m]].groupby(["probe_id", "ts"]).size().index
            hit = set((int(p), t) for p, t in hit)
            tp = len(hit & truth)
            summary[f"{m}_precision_vs_injected"] = tp / len(hit) if hit else None
            summary[f"{m}_recall_vs_injected"] = tp / len(truth) if truth else None

    flagged = df[df["zscore_flag"] | df["iforest_flag"]]
    replace_table(flagged[["probe_id", "msm_id", "ts", "median_rtt", "loss_pct", "zscore_flag", "iforest_flag",
                           "iforest_score"]], "anomalies")
    top = flagged.sort_values("iforest_score", ascending=False).head(15)[
        ["probe_id", "msm_id", "ts", "median_rtt", "loss_pct", "z_rtt", "zscore_flag", "iforest_flag"]]
    (config.RESULTS_DIR / "anomaly.json").write_text(json.dumps(summary, indent=2))
    (config.RESULTS_DIR / "anomaly.md").write_text(
        "# Anomaly detection results\n\n" + "\n".join(f"- {k}: {v}" for k, v in summary.items()) +
        f"\n\n## Strangest hours (Isolation Forest score)\n\n{md_table(top.astype({'ts': str}), '{:.2f}')}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
