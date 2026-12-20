# Central Asia Internet Health Monitor: report

Course: Data Mining and Storage, Ala-Too International University. Team: Noureldin and [teammate].
Date: December 2026. Data period: 22 Nov – 19 Dec 2026 (28 days, UTC).

All numbers below come from `docs/results/` after one full run of the pipeline on real data.

## 1. Question

How good is internet connectivity in Kyrgyzstan, Kazakhstan, Uzbekistan and Tajikistan, and how
does it differ between countries and ISPs? Concretely:

- Can we forecast next-hour latency better than simple rules?
- Do ISPs form natural quality groups, and are those groups better than just "country"?

## 2. Data

| Source | Format | What we got | Snapshot |
|---|---|---|---|
| RIPE Atlas probes | JSON | 176 connected probes (KZ 106, TJ 27, KG 22, UZ 21) | 20 Dec 2026 |
| RIPE Atlas ping results (k-, f-, l-root, measurements 1001/1004/1008) | JSON | 4,874,542 ping results (14.5 million packets) | 22 Nov – 19 Dec 2026 |
| PeeringDB (net, netixlan, ix) | JSON | 44 of 56 ISPs found, 81 ISP–IXP links, 29 IXPs | 20 Dec 2026 |
| iptoasn ip2asn-v4 | TSV | 540,291 IP ranges | 20 Dec 2026 |

Why root DNS servers: every probe already pings them every 4 minutes (RIPE Atlas built-in
measurements), so we get a long, regular time series for free. Limitation: they are anycast, so a
change in latency can mean a routing change to another copy of the server, not a worse ISP.

## 3. Cleaning

| Rule | Rows before | Rows after | Removed | Why |
|---|---|---|---|---|
| Drop probes without IPv4 ASN | 176 | 176 | 0 | can't link them to an ISP |
| Check probe ASN with iptoasn | 174 | 174 agree | 0 | a mismatch would show a moved or mislabelled probe |
| Drop duplicates (probe, target, timestamp) | 4,874,542 | 4,874,542 | 0 | the same result could appear twice when downloads overlap |
| Drop results with sent = 0 | 4,874,542 | 4,871,651 | 2,891 | nothing was measured |
| Drop packets with RTT ≤ 0 or > 5000 ms | 14,474,854 packets | 14,474,846 | 8 | physically impossible |
| Aggregate to hourly rows | 4,871,651 | 324,409 | — | ~15 results/hour are noisy; hours match the forecast task |
| Drop series with < 70% of hours | 324,409 | 314,434 | 9,975 | too many gaps make lag features meaningless |

Timeouts are counted as lost packets, not dropped: a timeout is a measurement. RIPE Atlas data is
already clean (no duplicates, 8 bad packets), so the biggest effect is the coverage rule, which
removed 19 probes that were offline for long periods. Final data: 157 probes, 56 ISPs, 314,434 hourly rows.

## 4. Database

PostgreSQL, 9 tables (picture: `docs/schema.png`, source: `src/db/schema.sql`):
6 lookup tables (`countries`, `asns`, `probes`, `targets`, `ixps`, `asn_ixp`), the main fact table
`ping_hourly`, and 2 result tables (`forecasts`, `asn_clusters`) so the dashboard reads only from
the database.

Why a relational database: the data is relational (probe → ISP → IXPs, many-to-many), and almost
every question is a join plus a time range. Design decisions:

- `ping_hourly` primary key (probe, target, hour) blocks duplicate measurements at the database level.
- Index on `(probe_id, ts)` for "one probe over time" queries (dashboard, forecasting).
- `asns.ixp_count` is NULL when the ISP is not in PeeringDB: unknown is not zero.
- `asn_ixp` is a many-to-many link table (an ISP can be at several IXPs).
- `loss_pct` has a CHECK constraint (0–100).

11 queries in `src/db/queries.sql`, all results in `docs/results/sql_results.md`. Main findings:

**Q2. Typical latency per country** (median of hourly medians):

| Country | Median RTT | Avg jitter | Avg loss |
|---|---|---|---|
| KG | 10.6 ms | 1.67 ms | 0.51% |
| KZ | 19.7 ms | 1.14 ms | 0.47% |
| UZ | 66.4 ms | 2.36 ms | 0.88% |
| TJ | 67.7 ms | 1.41 ms | 1.00% |

Kyrgyzstan and Kazakhstan reach root servers 3–6 times faster than Uzbekistan and Tajikistan.
Q6 shows why for KG: k-root answers in 6.8 ms on average, which means there is a copy of k-root
inside or very near the country. Uzbekistan has no close copy of any of the three servers (51–77 ms).

**Q3. Worst ISP by packet loss in each country:** KazNIC Semey (KZ, 15.2%), Babilon-T (TJ, 2.7%),
Alfa Telecom (KG, 2.5%), Uzbektelekom BRM-AS (UZ, 1.7%). KazNIC Semey also has the most hours with
more than 20% loss (607 hours, Q9).

**Q4. Evening effect:** average latency is lowest in the early morning (29.2 ms) and highest at
21:00 local time (31.2 ms), about 7% higher. Small but consistent with evening congestion.

**Q5. IXP membership:** ISPs at 2+ IXPs have the lowest average latency (26.1 ms), but ISPs at
1 IXP are slower (35.9 ms) than ISPs at 0 IXPs (29.9 ms). So there is no clear "more IXPs = faster"
pattern. The country (and which root server copy is nearby) matters more than IXP count.

## 5. EDA

Charts in `docs/eda/` (interactive HTML) and `notebooks/01_eda.ipynb`:

1. Latency by country: KG and KZ have low medians (10.6 and 19.7 ms); UZ is high for almost all
   probes (middle half 45–89 ms); TJ is split: some probes ~1 ms, others ~90 ms.
2. Packet loss per hour: 96.6% of hours lose no packet at all; loss comes in rare bursts.
3. Hour of day: a small evening rise, as in Q4.
4. Daily trend: KG and KZ are flat over the 4 weeks (within ±1.5 ms). TJ and UZ jump between days
   (TJ daily median from 4.8 to 76.9 ms): routing changes to a different copy of the root server.
5. ISP scatter (latency vs loss): most ISPs are in the low/low corner; a few are high on one axis only.
6. Correlation: median and p95 RTT are strongly correlated (0.96); loss is almost independent of
   latency and jitter (correlation below 0.1).
7. Coverage: after cleaning, 96% of probes have data for more than 95% of hours.

## 6. Mining task 1: next-hour latency forecast

- Target: median RTT of the next hour, per probe and root server.
- Features: lags 1, 2, 3, 24 h; rolling mean/std over the past 6 h and 24 h; loss and jitter of the
  previous hour; hour of day; day of week; country; target server.
- Model: LightGBM. It predicts the **change** from the last hour (prediction = last value + change),
  because RTT ranges from 0.2 ms to 200+ ms and trees predict a level poorly over such a wide range.
- Baselines: last hour's value; same hour yesterday.
- Evaluation: train on 22 Nov – 12 Dec (188,088 rows), test on 13–19 Dec. A second test uses 31
  probes (20%) that were never in training. MAE and RMSE in ms, on the same rows for every method.

| Test set | Last value MAE / RMSE | Same hour yesterday MAE / RMSE | LightGBM MAE / RMSE |
|---|---|---|---|
| Last 7 days (62,301 rows) | **0.58** / 4.95 | 3.13 / 13.56 | 0.74 / **4.59** |
| Unseen probes (15,507 rows) | **0.69** / 4.94 | 3.85 / 13.65 | 0.95 / **4.66** |

Honest interpretation:

- **"Same hour yesterday" is a bad rule here.** Latency to root servers has almost no daily cycle
  (Q4: ±1 ms), but it has sudden level jumps (routing changes). After a jump, yesterday's value is wrong.
- **"Last value" is the best for a typical hour** (lowest MAE). Most hours are the same as the
  previous one, and nothing beats copying it.
- **LightGBM is best on RMSE** (7% lower than last value on the time test, 6% on unseen probes), so
  it makes fewer big misses, but it is slightly worse on a typical hour. Hour of day, jitter and
  recent variability are its most used features: it learned when a jump is likely.
- It works the same on unseen probes, so it learned general patterns, not each probe's level.

In short: next-hour latency is mostly "the same as now"; the model only adds value around changes.

## 7. Mining task 2: clustering ISPs

- Unit: 56 ISPs (ASNs).
- Features (standardised): log median RTT, log p95 RTT, jitter, loss %, IXP count, in-PeeringDB flag.
- Baseline: "cluster = country". Methods: KMeans (k from 2 to 6, best silhouette) and DBSCAN
  (eps from the 3rd-nearest-neighbour distances, min_samples = 3).
- Metrics: silhouette (higher is better), Davies–Bouldin (lower is better); DBSCAN noise excluded.

| Method | Clusters | Silhouette | Davies–Bouldin | Noise |
|---|---|---|---|---|
| Country baseline | 4 | -0.08 | 4.48 | 0 |
| KMeans | 6 | 0.44 | 0.63 | 0 |
| DBSCAN | 5 | 0.49 | 0.55 | 11 |

The country baseline has a negative silhouette: ISPs in the same country do **not** behave alike,
so country is a poor grouping. KMeans and DBSCAN both find clear groups. DBSCAN scores a bit higher,
but only because it leaves 11 ISPs out as noise; KMeans groups all of them.

KMeans clusters in plain words:

| Cluster | ISPs | Description |
|---|---|---|
| 4 | 30 | the typical ISP: fast (~21 ms), stable, low loss, 1 IXP |
| 2 | 12 | fast (~14 ms), stable, low loss, not at any IXP or not in PeeringDB |
| 1 | 9 | very fast (~1.4 ms): a root server copy is inside their network or city |
| 0 | 2 | unstable: jitter ~10 ms and 1.4% loss (Alfa Telecom KG, PS Internet KZ) |
| 3 | 2 | big national carriers at 12–17 IXPs (Kazakhtelecom, Transtelecom) |
| 5 | 1 | very fast but 15% loss: KazNIC Semey, an outlier on its own |

## 8. Data leakage check

| Risk | How we prevented it |
|---|---|
| Random split lets the model see the future | Split by time only; the code asserts `max(train ts) < min(test ts)` |
| A rolling mean that includes the current hour contains the answer | `shift(1)` before every lag and rolling feature; `pytest` checks it |
| A missing hour makes "lag 1" silently mean 2 hours ago | Series are put on a full hourly grid first; a test checks the gap stays empty |
| The model memorises each probe | Second test set with 31 probes never seen in training; an assert checks they are not in train |
| Baselines scored on easier rows | All three methods are scored on exactly the same rows |

Clustering is unsupervised and describes the whole period, so it has no train/test split; its
scaler is fitted on all ISPs on purpose.

## 9. Limitations and mistakes

- Anycast targets: latency changes can be routing changes, not ISP quality. This also mixes into
  the IXP comparison (Q5) and the clusters.
- RIPE Atlas probes are volunteer devices, often in offices and data centres, so they don't
  represent every home user. Kazakhstan has 98 of the 157 probes, and some ISPs have only one probe.
- 28 days is short for weekly patterns.
- PeeringDB is self-reported; 12 ISPs are missing, so their IXP count is unknown.
- Mistakes we found and fixed are listed in `ai_log.md`.

## 10. Conclusion

Kyrgyzstan and Kazakhstan reach the root DNS servers in 10–20 ms, Uzbekistan and Tajikistan in
about 67 ms; packet loss is under 1% everywhere on average, but a few ISPs (KazNIC Semey, Babilon-T,
Alfa Telecom) have frequent bad hours. Next-hour latency is very hard to beat with a model: "same as
last hour" wins on a typical hour, and LightGBM only helps by reducing big misses (RMSE 7% lower).
ISPs cluster clearly by behaviour (silhouette 0.44–0.49), and these groups are much better than
grouping by country (silhouette -0.08), so the ISP matters more than the country.

## 11. Use of AI

See `ai_log.md`.
