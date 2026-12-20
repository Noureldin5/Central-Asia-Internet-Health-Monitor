"""Download the iptoasn.com IPv4 -> ASN table (TSV, gzipped, public domain, updated hourly).

Columns (no header): range_start, range_end, AS_number, country_code, AS_description.
We use it for two things: AS names for ISPs that are missing from PeeringDB, and the
country/ASN of each target IP.
"""
import time

from src import config
from src.collect.http import SESSION

URL = "https://iptoasn.com/data/ip2asn-v4.tsv.gz"


def main():
    path = config.RAW_DIR / "iptoasn" / "ip2asn-v4.tsv.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and time.time() - path.stat().st_mtime < 86400:
        print("iptoasn: cached copy is less than a day old")
        return
    print("iptoasn: downloading")
    resp = SESSION.get(URL, timeout=300)
    resp.raise_for_status()
    path.write_bytes(resp.content)
    print(f"  saved {len(resp.content) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
