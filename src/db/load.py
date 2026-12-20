"""Create the schema and load the clean CSVs into PostgreSQL.

Order matters because of the foreign keys: parents (countries, asns) before children (probes, ping_hourly).
Run: python -m src.db.load
"""
import io

import pandas as pd
from sqlalchemy import create_engine, text

from src import config

ORDER = ["countries", "asns", "probes", "targets", "ixps", "asn_ixp"]


def engine():
    return create_engine(config.DATABASE_URL)


def copy_df(eng, df, table):
    """Bulk-load a DataFrame with PostgreSQL COPY (empty cells become NULL)."""
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False)
    buf.seek(0)
    raw = eng.raw_connection()
    try:
        with raw.cursor() as cur:
            with cur.copy(f"COPY {table} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv)") as copy:
                copy.write(buf.read())
        raw.commit()
    finally:
        raw.close()


def main():
    eng = engine()
    with eng.begin() as conn:
        conn.execute(text((config.ROOT / "src" / "db" / "schema.sql").read_text()))
    for table in ORDER:
        df = pd.read_csv(config.CLEAN_DIR / f"{table}.csv")
        if table == "asns":
            df["ixp_count"] = df["ixp_count"].astype("Int64")    # keeps NULL for "unknown"
            df["info_type"] = df["info_type"].where(df["info_type"].notna(), None)
        df.to_sql(table, eng, if_exists="append", index=False, method="multi", chunksize=5000)
        print(f"  {table}: {len(df):,} rows")
    # The big table goes in with COPY: much faster than INSERTs and no parameter limit.
    hourly = pd.read_csv(config.CLEAN_DIR / "ping_hourly.csv.gz")
    copy_df(eng, hourly, "ping_hourly")
    print(f"  ping_hourly: {len(hourly):,} rows")
    with eng.begin() as conn:
        conn.execute(text("ANALYZE"))


if __name__ == "__main__":
    main()
