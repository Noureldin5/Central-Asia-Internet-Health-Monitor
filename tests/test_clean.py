"""Small checks for the cleaning rules. Run: pytest -q"""
import pandas as pd

from src.clean.clean import hourly_from_results, ip_to_int


def test_hourly_loss_and_median():
    # Two results in the same hour: 3 of 3 packets, then 1 of 3 (2 timeouts).
    df = pd.DataFrame({
        "probe_id": [1, 1], "msm_id": [1001, 1001],
        "timestamp": [1_700_000_000, 1_700_000_240], "sent": [3, 3],
        "rtts": [[10.0, 12.0, 11.0], [50.0]],
    })
    h = hourly_from_results(df)
    assert len(h) == 1
    row = h.iloc[0]
    assert abs(row["loss_pct"] - 100 * (1 - 4 / 6)) < 1e-9     # timeouts count as lost packets
    assert row["median_rtt"] == 11.5                            # median of 10, 11, 12, 50
    assert row["n_results"] == 2


def test_hour_with_all_packets_lost_has_no_rtt():
    df = pd.DataFrame({"probe_id": [1], "msm_id": [1001], "timestamp": [1_700_000_000],
                       "sent": [3], "rtts": [[]]})
    h = hourly_from_results(df)
    assert h["loss_pct"].iat[0] == 100
    assert pd.isna(h["median_rtt"].iat[0])                      # NULL, not 0


def test_ip_to_int():
    assert ip_to_int("0.0.0.1") == 1
    assert ip_to_int("1.0.0.0") == 1 << 24
