"""Mining task 1: forecast the NEXT hour's median RTT for each probe and target.

Baselines:  (a) last value: same as the previous hour   (b) same hour yesterday
Model:      LightGBM on lag, rolling and calendar features; it predicts the change from the last hour
Metrics:    MAE and RMSE on two test sets
            1. time test   : the last 7 days, for probes the model trained on
            2. unseen probes: the last 7 days, for 20% of probes the model NEVER saw in training
Leakage rules (also checked with asserts below):
  - split by time, never randomly: max(train ts) < min(test ts)
  - every lag / rolling feature uses shift(1) first, so row t only sees hours <= t-1
  - series are put on a full hourly grid first, so "lag 24" really means 24 hours ago
Run: python -m src.mining.forecast
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd

from src import config
from src.mining.data import load_hourly, replace_table, split_time
from src.utils import md_table

FEATURES = ["lag_1", "lag_2", "lag_3", "lag_24", "roll_mean_6", "roll_std_6", "roll_mean_24",
            "loss_lag_1", "jitter_lag_1", "hour_utc", "dayofweek", "target_id", "country_id"]


def build_features(df):
    """One row per probe, target and hour. Only PAST values are used as features."""
    out = []
    for (probe, msm), g in df.groupby(["probe_id", "msm_id"]):
        g = g.set_index("ts").sort_index()
        full = pd.date_range(g.index.min(), g.index.max(), freq="h")        # full hourly grid
        g = g.reindex(full)
        g["probe_id"], g["msm_id"] = probe, msm
        g["country_code"] = g["country_code"].ffill().bfill()
        y = g["median_rtt"]
        past = y.shift(1)                                                   # shift BEFORE rolling
        g["lag_1"], g["lag_2"], g["lag_3"], g["lag_24"] = past, y.shift(2), y.shift(3), y.shift(24)
        g["roll_mean_6"] = past.rolling(6, min_periods=3).mean()
        g["roll_std_6"] = past.rolling(6, min_periods=3).std()
        g["roll_mean_24"] = past.rolling(24, min_periods=12).mean()
        g["loss_lag_1"] = g["loss_pct"].shift(1)
        g["jitter_lag_1"] = g["jitter"].shift(1)
        out.append(g.rename_axis("ts").reset_index())
    f = pd.concat(out, ignore_index=True)
    f["hour_utc"] = f["ts"].dt.hour
    f["dayofweek"] = f["ts"].dt.day_of_week
    f["country_id"] = f["country_code"].map({c: i for i, c in enumerate(config.COUNTRIES)})
    f["target_id"] = f["msm_id"].map({m: i for i, m in enumerate(config.MEASUREMENTS)})   # 0, 1, 2
    return f[f["median_rtt"].notna()]           # we only score hours that have a real answer


def scores(y, pred):
    err = y - pred
    return {"MAE": float(np.mean(np.abs(err))), "RMSE": float(np.sqrt(np.mean(err ** 2))), "n": int(len(y))}


def main():
    df = load_hourly()
    feats = build_features(df)
    split = split_time(feats["ts"])

    rng = np.random.default_rng(config.RANDOM_STATE)
    probes = feats["probe_id"].unique()
    unseen = set(rng.choice(probes, size=max(1, int(0.2 * len(probes))), replace=False))

    train = feats[(feats["ts"] < split) & ~feats["probe_id"].isin(unseen)].dropna(subset=["lag_1"])
    test_time = feats[(feats["ts"] >= split) & ~feats["probe_id"].isin(unseen)]
    test_unseen = feats[(feats["ts"] >= split) & feats["probe_id"].isin(unseen)]

    # ---- leakage checks -----------------------------------------------------------------
    assert train["ts"].max() < test_time["ts"].min(), "time leak: train overlaps test"
    assert not set(train["probe_id"]) & unseen, "unseen probes leaked into training"
    sample = feats.dropna(subset=["lag_1"]).iloc[100]
    prev = feats[(feats.probe_id == sample.probe_id) & (feats.msm_id == sample.msm_id) &
                 (feats.ts == sample.ts - pd.Timedelta(hours=1))]
    assert prev.empty or np.isclose(prev["median_rtt"].iat[0], sample["lag_1"]), "lag_1 is not the previous hour"

    model = lgb.LGBMRegressor(n_estimators=400, learning_rate=0.05, num_leaves=31, min_child_samples=20,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                              random_state=config.RANDOM_STATE, verbose=-1)
    # The model predicts the CHANGE from the last hour, not the RTT itself. RTT ranges from 0.2 ms
    # (a root server copy inside the ISP) to 200+ ms, and trees can only output averages of training
    # values, so predicting the level directly is coarse. Prediction = last value + predicted change.
    model.fit(train[FEATURES], train["median_rtt"] - train["lag_1"], categorical_feature=["target_id", "country_id"])

    results, rows = {}, []
    for name, test in [("time", test_time), ("unseen_probes", test_unseen)]:
        t = test.dropna(subset=["lag_1", "lag_24"]).copy()      # same rows for every method = fair comparison
        t["model"] = t["lag_1"] + model.predict(t[FEATURES])
        results[name] = {
            "baseline_last_value": scores(t["median_rtt"], t["lag_1"]),
            "baseline_same_hour_yesterday": scores(t["median_rtt"], t["lag_24"]),
            "lightgbm": scores(t["median_rtt"], t["model"]),
        }
        rows.append(t.assign(test_set=name)[["probe_id", "msm_id", "ts", "median_rtt", "lag_1", "lag_24", "model",
                                             "test_set"]])

    out = pd.concat(rows).rename(columns={"median_rtt": "actual", "lag_1": "last_value",
                                          "lag_24": "same_hour_yesterday"})
    replace_table(out, "forecasts")

    importance = pd.Series(model.feature_importances_, index=FEATURES).sort_values(ascending=False)
    table = pd.DataFrame([{"test_set": ts, "method": m, **v} for ts, d in results.items() for m, v in d.items()])
    info = {"split_time": str(split), "train_rows": len(train), "train_max_ts": str(train["ts"].max()),
            "unseen_probes": sorted(int(p) for p in unseen), "results": results,
            "feature_importance": importance.to_dict()}
    (config.RESULTS_DIR / "forecast.json").write_text(json.dumps(info, indent=2, default=str))
    (config.RESULTS_DIR / "forecast.md").write_text(
        f"# Forecast results\n\nTrain: before {split} ({len(train):,} rows). Test: from {split}.\n"
        f"Unseen probes (never in training): {sorted(int(p) for p in unseen)}\n\n"
        f"{md_table(table, '{:.2f}')}\n\n## Feature importance (split counts)\n\n"
        f"{md_table(importance.rename('importance').reset_index().rename(columns={'index': 'feature'}))}\n")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
