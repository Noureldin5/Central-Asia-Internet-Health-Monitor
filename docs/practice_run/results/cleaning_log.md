# Cleaning log

Source folder: `data/raw_sample`

| rule | rows_before | rows_after | removed |
|---|---|---|---|
| probes: drop probes without asn_v4 | 38 | 38 | 0 |
| check: iptoasn ASN == RIPE ASN (probes with address) | 38 | 38 | 0 |
| results: raw ping results (flattened) | 1136760 | 1136760 | 0 |
| results: drop duplicate (probe, msm, timestamp) | 1136760 | 1135080 | 1680 |
| results: drop results with sent == 0 | 1135080 | 1135080 | 0 |
| packets: drop impossible RTTs (<=0 or >5000 ms) | 3336008 | 3336008 | 0 |
| results -> hourly rows (probe, msm, hour) | 1135080 | 75672 | 1059408 |
| hourly: drop series with < 70% of hours | 75672 | 74592 | 1080 |