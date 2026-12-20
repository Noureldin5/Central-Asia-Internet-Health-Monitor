# Running guide (for a teammate starting from zero)

About 15 minutes the first time. You do **not** need to download data: the cleaned data is in
`data/clean/` in the repo.

## 0. Install once

- **Python 3.10 – 3.13** (python.org). On Windows tick "Add Python to PATH" during install.
- **Docker Desktop** (docker.com). Start it and wait until it says "running".
- **Git** (git-scm.com).

## 1. Get the code

```bash
git clone <our GitHub repo link>
cd internet-health-monitor
```

## 2. Python environment

Mac / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell refuses to run the activate script, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 3. Start the database

```bash
docker compose up -d
```

This starts PostgreSQL on port 5432 (user, password and database are all `ihm`).

> Port 5432 already used (you have another PostgreSQL installed)? Use 5433 instead:
> Mac/Linux: `IHM_PG_PORT=5433 docker compose up -d` and then
> `export DATABASE_URL=postgresql+psycopg://ihm:ihm@localhost:5433/ihm`
> Windows: `$env:IHM_PG_PORT=5433; docker compose up -d` and then
> `$env:DATABASE_URL="postgresql+psycopg://ihm:ihm@localhost:5433/ihm"`
> (set `DATABASE_URL` again in every new terminal).

## 4. Run the pipeline (about 3 minutes)

Run these one by one. Each prints what it did.

```bash
python -m src.db.load            # create the 9 tables and load data/clean into PostgreSQL
python -m src.db.run_queries     # 11 SQL queries -> docs/results/sql_results.md
python -m src.eda                # 7 charts -> docs/eda/*.html (open them in a browser)
python -m src.mining.forecast    # task 1: forecast, prints MAE/RMSE table
python -m src.mining.cluster     # task 2: clustering, prints silhouette table
python -m pytest -q              # 6 tests: cleaning maths and leakage rules
```

Mac/Linux with `make`: `make db queries eda mine test` does the same.

You should see these numbers (same as in `report.md`):

- forecast, test set "time": last value MAE 0.58, LightGBM MAE 0.74 and RMSE 4.59
- clustering: country baseline silhouette -0.08, KMeans 0.44, DBSCAN 0.49
- tests: `6 passed`

## 5. Open the dashboard

```bash
streamlit run app/streamlit_app.py
```

It opens http://localhost:8501. Click through the 4 pages in the left sidebar: Map, Latency over
time, Forecast, Clusters. Stop it with Ctrl+C.

## 6. Optional: download fresh data yourself (about 30 minutes)

```bash
python -m src.collect.run_all    # RIPE Atlas + PeeringDB + iptoasn -> data/raw/
python -m src.clean.clean        # data/raw -> data/clean, prints the cleaning log
```

Then repeat steps 4 and 5. Numbers will change a little because the 28-day window moves.

## Problems we already hit

| Error | Fix |
|---|---|
| `connection refused` / `could not connect to server` | Docker Desktop is not running, or you forgot `docker compose up -d` |
| `password authentication failed for user "ihm"` | another PostgreSQL is on 5432: use the port 5433 steps in section 3 |
| `ModuleNotFoundError: No module named 'src'` | run commands from the project folder (the one with `README.md`), not from `src/` |
| `ModuleNotFoundError` for pandas, lightgbm, ... | the virtual environment is not active: repeat the `activate` line from step 2 |
| Dashboard shows "Could not load data" | run step 4 first; the app only reads from the database |

## Stop everything

```bash
docker compose down          # stops PostgreSQL, keeps the data
docker compose down -v       # also deletes the database (step 4 rebuilds it)
```
