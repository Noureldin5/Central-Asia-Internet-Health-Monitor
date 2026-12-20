"""Project-wide settings. Every script imports from here, so a change is made in one place."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Which raw folder the pipeline reads.
#   data/raw         -> real data downloaded by `python -m src.collect.run_all`
#   data/raw_sample  -> practice data made by `python -m src.collect.make_sample` (NOT real)
RAW_DIR = Path(os.getenv("RAW_DIR", "data/raw"))
if not RAW_DIR.is_absolute():
    RAW_DIR = ROOT / RAW_DIR
CLEAN_DIR = ROOT / "data" / "clean"
RESULTS_DIR = ROOT / "docs" / "results"

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://ihm:ihm@localhost:5432/ihm")

COUNTRIES = {"KG": "Kyrgyzstan", "KZ": "Kazakhstan", "UZ": "Uzbekistan", "TJ": "Tajikistan"}

# RIPE Atlas built-in IPv4 ping measurements to DNS root servers.
# IDs are from https://atlas.ripe.net/docs/built-in-measurements/ (each runs every 240 s).
# We keep three targets instead of all 13 so 4 weeks of data stays small.
MEASUREMENTS = {1001: "k.root-servers.net", 1004: "f.root-servers.net", 1008: "l.root-servers.net"}

DAYS_BACK = int(os.getenv("DAYS_BACK", "28"))   # how much history to download
TEST_DAYS = 7                                     # last week = test set (time split)
MIN_COVERAGE = 0.70                               # drop probe/target series with <70% of hours present
MIN_ASNS_FOR_ASN_CLUSTERING = 15                  # fewer ASNs than this -> cluster probes instead
RANDOM_STATE = 42
