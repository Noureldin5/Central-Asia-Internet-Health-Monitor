"""Shared loading code for the mining scripts: everything is read from PostgreSQL."""
import pandas as pd
from sqlalchemy import create_engine, text

from src import config


def engine():
    return create_engine(config.DATABASE_URL)


def load_hourly():
    q = """SELECT h.*, p.country_code, p.asn
           FROM ping_hourly h JOIN probes p USING (probe_id)
           ORDER BY h.probe_id, h.msm_id, h.ts"""
    with engine().connect() as conn:
        df = pd.read_sql(text(q), conn)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df


def split_time(ts):
    """The ONE place where the train/test split time is decided: the last TEST_DAYS days are test."""
    return ts.max().floor("D") - pd.Timedelta(days=config.TEST_DAYS - 1)


def replace_table(df, table):
    """Delete the old rows of a results table and write the new ones."""
    eng = engine()
    with eng.begin() as conn:
        conn.execute(text(f"DELETE FROM {table}"))
    df.to_sql(table, eng, if_exists="append", index=False, method="multi", chunksize=5000)
