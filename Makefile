# Short commands for the whole pipeline. On Windows without make, run the python lines by hand.
PY ?= python

.PHONY: db-up collect clean db queries eda mine test app all

db-up:            ## start PostgreSQL in Docker
	docker compose up -d

collect:          ## download real data: RIPE Atlas, PeeringDB, iptoasn  (takes a while)
	$(PY) -m src.collect.run_all

clean:            ## raw files -> data/clean/*.csv, with a cleaning log
	$(PY) -m src.clean.clean

db:               ## create tables and load data/clean into PostgreSQL
	$(PY) -m src.db.load

queries:          ## run src/db/queries.sql -> docs/results/sql_results.md
	$(PY) -m src.db.run_queries

eda:              ## EDA charts -> docs/eda/*.html
	$(PY) -m src.eda

mine:             ## forecasting and clustering -> DB tables + docs/results
	$(PY) -m src.mining.forecast
	$(PY) -m src.mining.cluster

test:
	$(PY) -m pytest -q

app:
	streamlit run app/streamlit_app.py

all: collect clean db queries eda mine   ## the real run
