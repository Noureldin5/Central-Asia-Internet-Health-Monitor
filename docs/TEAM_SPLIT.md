# Team split

Same split as our plan from 10 Dec. Each person **owns** their part (can explain every line), but
the defence is individual, so each of us must also be able to explain the other part at a basic
level. Read the other person's files at least once and run the whole pipeline yourself
(`docs/RUNNING_GUIDE.md`).

## Noureldin: data in, database, forecasting

| Part | Files | Be ready to explain |
|---|---|---|
| Data collection | `src/collect/ripe_atlas.py`, `peeringdb.py`, `iptoasn.py`, `http.py` | the 3 sources and formats; why root DNS servers; measurement IDs 1001/1004/1008; caching and rate limits (PeeringDB 20/min); retries |
| Database | `src/db/schema.sql`, `load.py`, `docs/schema.png` | why PostgreSQL; every table, primary and foreign key; why `ixp_count` NULL ≠ 0; the index on (probe_id, ts); why COPY for the big table |
| SQL queries | `src/db/queries.sql`, `run_queries.py` | Q2, Q3, Q4, Q5 line by line: joins, `PERCENTILE_CONT`, `RANK() OVER (PARTITION BY ...)`, `AT TIME ZONE` |
| Forecasting | `src/mining/forecast.py`, `src/mining/data.py` | features (lags, rolling, shift before rolling); the two baselines; why predict the change; MAE vs RMSE; why "last value" wins on MAE |
| Leakage | `tests/test_leakage.py`, report section 8 | time split and its assert; unseen probes; full hourly grid |

## Teammate: cleaning, EDA, clustering, dashboard

| Part | Files | Be ready to explain |
|---|---|---|
| Cleaning | `src/clean/clean.py`, `tests/test_clean.py`, `docs/results/cleaning_log.md` | the 7 rules and row counts; timeout = lost packet, not missing; median vs mean; p95; jitter; 70% coverage rule; iptoasn binary search |
| EDA | `src/eda.py`, `notebooks/01_eda.ipynb`, `docs/eda/` | what each of the 7 charts shows (report section 5); log scale; local time per country |
| Clustering | `src/mining/cluster.py` | features and why log + StandardScaler; KMeans (k by silhouette) vs DBSCAN (eps, noise = -1); silhouette and Davies–Bouldin; why country baseline is negative; the 6 clusters in words |
| Dashboard | `app/streamlit_app.py` | the 4 pages; it only reads from PostgreSQL; caching (`st.cache_data`); parameterised SQL (`:cc`) |

## Together

| Part | Files |
|---|---|
| README, report, AI log | `README.md`, `report.md`, `ai_log.md` (each adds at least one AI case of their own) |
| Defence practice | `docs/defence_notes.md`: ask each other the questions out loud |

## Defence: 10-minute explanation (who says what)

| Minutes | Speaker | Content |
|---|---|---|
| 0–1 | Noureldin | the problem: how healthy is the internet in KG/KZ/UZ/TJ, which ISPs are worst |
| 1–3 | Noureldin | data: 3 sources, 4.9 million pings, database schema picture |
| 3–4 | Teammate | cleaning: rules and row counts |
| 4–5 | Teammate | EDA: KG/KZ 10–20 ms vs UZ/TJ ~67 ms, loss in rare bursts |
| 5–7 | Noureldin | forecast: baselines vs LightGBM, honest result, leakage check |
| 7–9 | Teammate | clustering: KMeans/DBSCAN vs country, clusters in plain words |
| 9–10 | Teammate | live dashboard demo |

If the teacher asks one person to present everything, that person does all of it: practise once alone.

## Before submitting (deadline 21 Dec)

| Task | Who |
|---|---|
| Push the repo to GitHub (public, or invite the teacher) | Noureldin |
| Teammate full name into `report.md`, README team split | Teammate |
| Add your own AI log case | Each |
| Record a 2–3 minute screen recording of the dashboard (all 4 pages), upload, get a link | Teammate |
| Run the whole pipeline once on your own laptop with `docs/RUNNING_GUIDE.md` | Teammate |
| Fill in the submission form: names, title, course "DM", GitHub link, recording link | Noureldin |
