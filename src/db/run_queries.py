"""Run every query in queries.sql and save the answers to docs/results/sql_results.md.
Run: python -m src.db.run_queries
"""
import re

import pandas as pd
from sqlalchemy import create_engine, text

from src import config
from src.utils import md_table


def load_queries():
    sql = (config.ROOT / "src" / "db" / "queries.sql").read_text()
    parts = re.split(r"^-- name: (.+)$", sql, flags=re.M)[1:]
    return list(zip(parts[0::2], [p.strip().rstrip(";") for p in parts[1::2]]))


def main():
    eng = create_engine(config.DATABASE_URL)
    out = ["# SQL query results\n"]
    for name, q in load_queries():
        with eng.connect() as conn:
            df = pd.read_sql(text(q), conn)
        out.append(f"## {name}\n\n```sql\n{q}\n```\n\n{md_table(df.head(30), '{:.2f}')}\n")
        print(f"{name}: {len(df)} rows")
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / "sql_results.md").write_text("\n".join(out))


if __name__ == "__main__":
    main()
