# Forecast results

Train: before 2026-12-04 00:00:00+00:00 (45,270 rows). Test: from 2026-12-04 00:00:00+00:00.
Unseen probes (never in training): [10003, 10005, 10016, 10017, 10023, 10026, 10032]

| test_set | method | MAE | RMSE | n |
|---|---|---|---|---|
| time | baseline_last_value | 2.69 | 5.05 | 15120 |
| time | baseline_same_hour_yesterday | 1.00 | 2.71 | 15120 |
| time | lightgbm | 1.02 | 2.29 | 15120 |
| unseen_probes | baseline_last_value | 2.43 | 8.84 | 3528 |
| unseen_probes | baseline_same_hour_yesterday | 1.03 | 8.12 | 3528 |
| unseen_probes | lightgbm | 1.01 | 5.85 | 3528 |

## Feature importance (split counts)

| feature | importance |
|---|---|
| lag_24 | 2435 |
| lag_1 | 1475 |
| hour_utc | 1435 |
| roll_std_6 | 1324 |
| jitter_lag_1 | 1065 |
| roll_mean_24 | 1054 |
| roll_mean_6 | 745 |
| lag_2 | 743 |
| lag_3 | 680 |
| dayofweek | 393 |
| loss_lag_1 | 301 |
| target_id | 177 |
| country_id | 173 |
