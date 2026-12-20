# Cleaning log

Source folder: `data/raw`

| rule | rows_before | rows_after | removed |
|---|---|---|---|
| probes: drop probes without asn_v4 | 176 | 176 | 0 |
| check: iptoasn ASN == RIPE ASN (probes with address) | 174 | 174 | 0 |
| results: raw ping results (flattened) | 4874542 | 4874542 | 0 |
| results: drop duplicate (probe, msm, timestamp) | 4874542 | 4874542 | 0 |
| results: drop results with sent == 0 | 4874542 | 4871651 | 2891 |
| packets: drop impossible RTTs (<=0 or >5000 ms) | 14474854 | 14474846 | 8 |
| results -> hourly rows (probe, msm, hour) | 4871651 | 324409 | 4547242 |
| hourly: drop series with < 70% of hours | 324409 | 314434 | 9975 |