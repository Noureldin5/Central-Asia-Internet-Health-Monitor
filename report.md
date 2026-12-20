# Central Asia Internet Health Monitor: report (DRAFT)

Course: Data Mining and Storage. Team: Noureldin and [teammate]. Date: [Dec 2026].

> Draft status: the structure and method are written. Every number marked **[real run]** must be
> filled from `docs/results/` after running the pipeline on real data. The code was tested on
> practice data only; those numbers are not results and must not appear here.

## 1. Question

How good is internet connectivity in Kyrgyzstan, Kazakhstan, Uzbekistan and Tajikistan, and how
does it differ between countries and ISPs? Concretely:

- Can we forecast next-hour latency better than simple rules?
- Do ISPs form natural quality groups, and are those groups better than just "country"?
- Can we flag unusual hours (outages, congestion) automatically?

## 2. Data

| Source | Format | Rows / size **[real run]** | Period |
|---|---|---|---|
| RIPE Atlas probes | JSON | [n] probes in 4 countries | snapshot [date] |
| RIPE Atlas ping results (k-, f-, l-root) | JSON | [n] results | [start] – [end] (28 days) |
| PeeringDB (net, netixlan, ix) | JSON | [n] ISPs found, [n] IXP links | snapshot [date] |
| iptoasn ip2asn-v4 | TSV | [n] IP ranges | snapshot [date] |

Why root DNS servers: every probe already pings them every 4 minutes (RIPE Atlas built-in
measurements), so we get a long, regular time series for free. Limitation: they are anycast, so a
change in latency can mean a routing change to another copy of the server, not a worse ISP.

## 3. Cleaning

Copy the table from `docs/results/cleaning_log.md` **[real run]** and comment on the biggest drops.

| Rule | Why |
|---|---|
| Drop probes without IPv4 ASN | can't link them to an ISP |
| Check ASN with iptoasn | a mismatch shows a moved or mislabelled probe |
| Drop duplicates (probe, target, timestamp) | the same result can appear twice when downloads overlap |
| Drop sent = 0; timeouts = lost | a timeout is a measurement (loss), not missing data |
| Drop RTT ≤ 0 or > 5000 ms | physically impossible or broken |
| Hourly aggregation | 15 results/hour are noisy; hours match the forecasting task |
| Drop series with < 70% of hours | too many gaps make lags and z-scores meaningless |

## 4. Database

PostgreSQL, 10 tables (schema in `docs/schema.png`, source `src/db/schema.sql`). Design decisions:

- `ping_hourly` primary key (probe, target, hour) blocks duplicates at the database level.
- `asns.ixp_count` is NULL when the ISP is not in PeeringDB: unknown is not zero.
- `asn_ixp` is a many-to-many link table (an ISP can be at several IXPs).
- Mining outputs are stored back in the database, so the dashboard only reads from PostgreSQL.

Queries: 11 in `src/db/queries.sql`, results in `docs/results/sql_results.md`. Pick 3–4 for the
report **[real run]**: country comparison (Q2), worst ISP per country (Q3), evening effect (Q4),
IXP effect (Q5).

## 5. EDA

Charts in `docs/eda/` and `notebooks/01_eda.ipynb`. For each, one sentence on what we see
**[real run]**: latency by country, loss distribution, hour-of-day pattern, daily trend,
ISP scatter (latency vs loss), correlations, coverage.

## 6. Mining task 1: next-hour latency forecast

- Target: median RTT of the next hour, per probe and root server.
- Features: lags 1, 2, 3, 24 h; rolling mean/std over the past 6 h and 24 h; loss and jitter of the
  previous hour; hour of day; day of week; country; target server.
- Model: LightGBM. Baselines: last hour's value; same hour yesterday.
- Evaluation: last 7 days as test (time split), plus 20% of probes never seen in training.
  Metrics: MAE and RMSE in milliseconds, on the same rows for all three.

| Test set | Last value MAE / RMSE | Same hour yesterday MAE / RMSE | LightGBM MAE / RMSE |
|---|---|---|---|
| Last 7 days | [real run] | [real run] | [real run] |
| Unseen probes | [real run] | [real run] | [real run] |

Interpretation **[real run]**: say plainly if LightGBM only ties a baseline. In testing, the
"same hour yesterday" rule was very strong for MAE and LightGBM mostly helped on RMSE (fewer big
misses). Check whether that holds on real data, and use the feature importance table to explain why.

## 7. Mining task 2: clustering ISPs

- Unit: ISP (ASN); if fewer than 15 ISPs have clean data, the code clusters probes instead.
- Features (standardised): log median RTT, log p95 RTT, jitter, loss %, IXP count, in-PeeringDB flag.
- Baseline: "cluster = country". Methods: KMeans (k from 2 to 6, best silhouette) and DBSCAN
  (eps from the 3rd-nearest-neighbour distances).
- Metrics: silhouette (higher is better), Davies–Bouldin (lower is better); DBSCAN noise excluded.

| Method | Clusters | Silhouette | Davies–Bouldin | Noise |
|---|---|---|---|---|
| Country baseline | 4 | [real run] | [real run] | 0 |
| KMeans | [k] | [real run] | [real run] | 0 |
| DBSCAN | [n] | [real run] | [real run] | [n] |

Describe each cluster in plain words (from `docs/results/cluster.md`) and name example ISPs.

## 8. Bonus: unusual hours

- z-score rule: an hour is unusual if latency is > 3 standard deviations above that series' normal
  level, or loss is > 3 sd above normal and at least 10%. Mean and sd come from training weeks only.
- Isolation Forest on (latency z-score, jitter ratio, loss %), fitted on training weeks.
- There are no true labels in real data, so we compare the two methods (how many hours each flags,
  overlap) and check the top flagged hours by hand **[real run]**.

## 9. Data leakage check

See README "How we avoid data leakage". The code asserts the time split and the unseen-probe split,
checks that `lag_1` equals the previous hour, and `pytest` tests the feature logic.

## 10. Limitations

- Anycast targets: latency changes can be routing changes.
- RIPE Atlas probes are volunteer devices, often in offices and data centres, so they don't
  represent every home user. Some ISPs have one probe.
- 28 days is short for weekly patterns.
- PeeringDB is self-reported; missing ISPs have unknown IXP counts.

## 11. Conclusion

[real run] Three to five sentences answering the questions in section 1.

## 12. Use of AI

See `ai_log.md`.
