# Forecast results

Train: before 2026-12-13 00:00:00+00:00 (188,088 rows). Test: from 2026-12-13 00:00:00+00:00.
Unseen probes (never in training): [6759, 6881, 7636, 7737, 61237, 62699, 62831, 64038, 64188, 64507, 64610, 64742, 64862, 65714, 1001963, 1001968, 1003686, 1004357, 1006425, 1010438, 1015163, 1015836, 1015900, 1015988, 1016911, 1017583, 1017857, 1017951, 1018048, 1018530, 1018771]

| test_set | method | MAE | RMSE | n |
|---|---|---|---|---|
| time | baseline_last_value | 0.58 | 4.95 | 62301 |
| time | baseline_same_hour_yesterday | 3.13 | 13.56 | 62301 |
| time | lightgbm | 0.74 | 4.59 | 62301 |
| unseen_probes | baseline_last_value | 0.69 | 4.94 | 15507 |
| unseen_probes | baseline_same_hour_yesterday | 3.85 | 13.65 | 15507 |
| unseen_probes | lightgbm | 0.95 | 4.66 | 15507 |

## Feature importance (split counts)

| feature | importance |
|---|---|
| hour_utc | 1610 |
| jitter_lag_1 | 1333 |
| lag_24 | 1259 |
| roll_std_6 | 1221 |
| roll_mean_24 | 1029 |
| lag_1 | 1022 |
| lag_3 | 878 |
| lag_2 | 837 |
| loss_lag_1 | 800 |
| dayofweek | 756 |
| roll_mean_6 | 749 |
| target_id | 380 |
| country_id | 126 |
