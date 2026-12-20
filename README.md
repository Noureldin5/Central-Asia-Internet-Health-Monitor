# Central Asia Internet Health Monitor

How healthy is the internet in Kyrgyzstan, Kazakhstan, Uzbekistan and Tajikistan? We take ping
measurements from RIPE Atlas probes in those countries, link each probe to its ISP and the internet
exchange points (IXPs) the ISP uses, store everything in PostgreSQL, and then:

1. **forecast** next-hour latency (LightGBM vs two simple baselines),
2. **cluster** ISPs by quality (KMeans and DBSCAN vs a "group by country" baseline),
3. show it all in a **Streamlit dashboard**.

Course: Data Mining and Storage, Ala-Too International University. Team of 2.

## Data sources (3 sources, 3 formats)

| Source | Format | What we take | Access |
|---|---|---|---|
| RIPE Atlas API v2 | JSON | probes in KG/KZ/UZ/TJ (connected only) and results of the built-in pings to the k-, f- and l-root DNS servers (measurements 1001, 1004, 1008, every 4 minutes) | free, no key |
| PeeringDB API | JSON | ISP (ASN) names and type, which IXPs each ISP is connected to | free, no key; 20 requests/min without a key, so results are cached in `data/raw/peeringdb/` |
| iptoasn.com `ip2asn-v4.tsv.gz` | TSV (gzipped) | IP range → ASN, country and name; used to check the probe's ASN and to name ISPs that are not in PeeringDB | free, public domain, updated hourly |

Caveats we know about: root DNS servers are **anycast** (many copies around the world), so latency
also depends on which copy a probe reaches. ISPs missing from PeeringDB have an **unknown** number of
IXPs (stored as NULL), which is not the same as zero.

## Quick start

You need Python 3.10+ and Docker (for PostgreSQL). On Windows without `make`, run the Python lines
from the `Makefile` by hand.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d             # PostgreSQL on localhost:5432, user/password/db = ihm
```

If port 5432 is already used by another PostgreSQL, start ours on 5433 and point the code at it:

```bash
IHM_PG_PORT=5433 docker compose up -d
export DATABASE_URL=postgresql+psycopg://ihm:ihm@localhost:5433/ihm
```

### Fastest way: use the clean data already in the repo

`data/clean/` (7 MB) is committed, so you can skip the 30-minute download:

```bash
make db queries eda mine     # load PostgreSQL, run SQL, charts, both mining tasks (~3 minutes)
make app                     # open http://localhost:8501
```

Step-by-step for a teammate (Windows and Mac/Linux): `docs/RUNNING_GUIDE.md`.

### Full run from the APIs (downloads fresh data)

```bash
python -m src.collect.run_all    # downloads 28 days of RIPE Atlas results + PeeringDB + iptoasn
python -m src.clean.clean        # cleaning rules -> data/clean/, log in docs/results/cleaning_log.md
python -m src.db.load            # schema + COPY into PostgreSQL
python -m src.db.run_queries     # 11 SQL queries -> docs/results/sql_results.md
python -m src.eda                # EDA charts -> docs/eda/*.html (or open notebooks/01_eda.ipynb)
python -m src.mining.forecast    # -> forecasts table, docs/results/forecast.md
python -m src.mining.cluster     # -> asn_clusters table, docs/results/cluster.md
streamlit run app/streamlit_app.py
```

Or simply `make all` then `make app`.

The download is the slow part: about 100 probes × 3 targets × 360 results/day × 28 days. It runs
day by day, saves each file to `data/raw/ripe/results/`, and skips files it already has, so you can
stop it and run it again. To try it fast first: `DAYS_BACK=2 python -m src.collect.run_all`.

### Tests

`pytest -q` checks the cleaning maths and the leakage rules (features only use the past, a missing
hour is not silently skipped, train and test don't overlap).

## Repository

```
src/config.py              settings (countries, measurements, paths, DATABASE_URL)
src/collect/               ripe_atlas.py, peeringdb.py, iptoasn.py, run_all.py
src/clean/clean.py         7 cleaning rules, each logged with rows before/after
src/db/schema.sql          9 tables (7 data + 2 mining outputs)
src/db/load.py             loads data/clean into PostgreSQL (COPY for the big table)
src/db/queries.sql         11 analysis queries; run_queries.py writes their results
src/eda.py                 EDA charts; notebooks/01_eda.ipynb runs them
src/mining/forecast.py     next-hour latency: LightGBM vs last value vs same hour yesterday
src/mining/cluster.py      ISP clusters: KMeans, DBSCAN vs country baseline
app/streamlit_app.py       dashboard (map, latency over time, forecast, clusters)
tests/                     pytest checks
docs/schema.png            database schema picture (docs/schema.dbml = same schema for dbdiagram.io)
report.md, ai_log.md, docs/defence_notes.md
```

## Database schema

```mermaid
erDiagram
    countries ||--o{ asns : has
    countries ||--o{ probes : has
    asns ||--o{ probes : hosts
    asns ||--o{ asn_ixp : joins
    ixps ||--o{ asn_ixp : has
    probes ||--o{ ping_hourly : measures
    targets ||--o{ ping_hourly : "is pinged in"
    probes ||--o{ forecasts : ""
    asns ||--o{ asn_clusters : ""
```

`ping_hourly` is the main table: one row per probe, target and UTC hour with median RTT, 95th
percentile RTT, jitter (standard deviation of RTT), packet loss % and the number of results.

## Cleaning rules (src/clean/clean.py)

1. Drop probes without an IPv4 ASN.
2. Check the probe's ASN against iptoasn (logged, not dropped).
3. Drop duplicate results (same probe, target, timestamp).
4. Drop results that sent 0 packets; a timed-out packet counts as lost, not as a missing value.
5. Drop impossible RTTs (≤ 0 ms or > 5000 ms), packet by packet.
6. Aggregate to hourly rows.
7. Drop probe–target series with data in fewer than 70% of hours.

## How we avoid data leakage

- **Time split**: the last 7 days are the test set; we assert `max(train time) < min(test time)`.
- **Past-only features**: lags and rolling means use `shift(1)` before `rolling`, on a full hourly
  grid, so a missing hour becomes "unknown" instead of quietly using a value from 2 hours ago.
- **Unseen probes**: 20% of probes are kept out of training completely, to check the model works
  for probes it has never seen.
- **Fit on train only**: the forecast model only sees training rows. (Clustering has no train/test
  split: it is unsupervised and describes the whole period, so its scaler is fitted on all ISPs.)
- Baselines are scored on exactly the same rows as the model.

## Team split

- Noureldin: data collection, database and SQL, forecasting, leakage check.
- Teammate: cleaning, EDA, clustering, Streamlit dashboard.
- Together: README, report, AI log, defence practice.

Details, who presents what, and the last tasks before submitting: `docs/TEAM_SPLIT.md`.
