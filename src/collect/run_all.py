"""Collect all three sources: python -m src.collect.run_all"""
from src.collect import iptoasn, peeringdb, ripe_atlas

if __name__ == "__main__":
    ripe_atlas.main()
    peeringdb.main()
    iptoasn.main()
    print("Done. Raw files are in data/raw/")
