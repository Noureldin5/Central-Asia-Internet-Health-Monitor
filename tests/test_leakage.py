"""Leakage checks for the forecasting features. Run: pytest -q"""
import numpy as np
import pandas as pd

from src import config
from src.mining.data import split_time
from src.mining.forecast import build_features


def toy_series(hours=72):
    ts = pd.date_range("2026-11-01", periods=hours, freq="h", tz="UTC")
    return pd.DataFrame({"probe_id": 1, "msm_id": list(config.MEASUREMENTS)[0], "ts": ts,
                         "country_code": "KG", "median_rtt": np.arange(hours, dtype=float),
                         "loss_pct": 0.0, "jitter": 1.0})


def test_features_only_use_the_past():
    f = build_features(toy_series()).set_index("ts")
    # median_rtt is 0, 1, 2, ... so every lag must be exactly the earlier value
    assert (f["lag_1"].dropna() == f.loc[f["lag_1"].notna(), "median_rtt"] - 1).all()
    assert (f["lag_24"].dropna() == f.loc[f["lag_24"].notna(), "median_rtt"] - 24).all()
    # a rolling mean of past values is always below the current (increasing) value
    rm = f["roll_mean_6"].dropna()
    assert (rm < f.loc[rm.index, "median_rtt"]).all()


def test_gap_hours_are_not_skipped():
    df = toy_series().drop(index=[10])          # one missing hour
    f = build_features(df).set_index("ts")
    hour_after_gap = df["ts"].iloc[10]          # the row that followed the dropped one
    assert pd.isna(f.loc[hour_after_gap, "lag_1"])   # lag_1 must be "unknown", not the value 2 hours ago


def test_time_split_has_no_overlap():
    ts = toy_series(24 * 30)["ts"]
    start = split_time(ts)
    assert ts[ts < start].max() < ts[ts >= start].min()
    assert (ts >= start).sum() == 24 * config.TEST_DAYS
