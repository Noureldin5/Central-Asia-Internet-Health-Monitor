# Short commands for the whole pipeline. On Windows without make, run the python lines by hand.
PY ?= python

.PHONY: db-up collect sample clean db queries eda mine test app all practice

db-up:            ## start PostgreSQL in Docker
	docker compose up -d

collect:          ## download real data: RIPE Atlas, PeeringDB, iptoasn  (takes a while)
	$(PY) -m src.collect.run_all

sample:           ## make PRACTICE data (not real) in data/raw_sample
	$(PY) -m src.collect.make_sample

clean:            ## raw files -> data/clean/*.csv, with a cleaning log
	$(PY) -m src.clean.clean

db:               ## create tables and load data/clean into PostgreSQL
	$(PY) -m src.db.load

queries:          ## run src/db/queries.sql -> docs/results/sql_results.md
	$(PY) -m src.db.run_queries

eda:              ## EDA charts -> docs/eda/*.html
	$(PY) -m src.eda

mine:             ## forecasting, clustering, anomaly detection -> DB tables + docs/results
	$(PY) -m src.mining.forecast
	$(PY) -m src.mining.cluster
	$(PY) -m src.mining.anomaly

test:
	$(PY) -m pytest -q

app:
	streamlit run app/streamlit_app.py

all: collect clean db queries eda mine   ## the real run

practice:         ## the whole pipeline on practice data
	$(MAKE) sample
	RAW_DIR=data/raw_sample $(MAKE) clean db queries eda mine
