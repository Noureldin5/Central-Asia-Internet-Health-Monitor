# SQL query results

## Q1. Probes, ISPs and hourly rows per country

```sql
SELECT c.country_code, c.name,
       COUNT(DISTINCT p.probe_id) AS probes,
       COUNT(DISTINCT p.asn)      AS isps,
       COUNT(h.*)                 AS hourly_rows
FROM countries c
LEFT JOIN probes p USING (country_code)
LEFT JOIN ping_hourly h ON h.probe_id = p.probe_id
GROUP BY c.country_code, c.name
ORDER BY probes DESC
```

| country_code | name | probes | isps | hourly_rows |
|---|---|---|---|---|
| KZ | Kazakhstan | 20 | 8 | 40320 |
| KG | Kyrgyzstan | 8 | 4 | 16128 |
| UZ | Uzbekistan | 5 | 4 | 10080 |
| TJ | Tajikistan | 4 | 3 | 8064 |

## Q2. Typical latency and loss per country (median of hourly medians)

```sql
SELECT p.country_code,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.median_rtt)::numeric, 1) AS median_rtt_ms,
       ROUND(AVG(h.jitter)::numeric, 2)   AS avg_jitter_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2) AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY p.country_code
ORDER BY median_rtt_ms
```

| country_code | median_rtt_ms | avg_jitter_ms | avg_loss_pct |
|---|---|---|---|
| KZ | 50.10 | 2.79 | 1.23 |
| KG | 76.90 | 4.26 | 2.14 |
| UZ | 92.60 | 5.38 | 2.93 |
| TJ | 133.70 | 8.37 | 4.63 |

## Q3. Worst ISP by packet loss in each country

```sql
WITH isp AS (
    SELECT p.country_code, a.asn, a.name, AVG(h.loss_pct) AS loss
    FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
    GROUP BY p.country_code, a.asn, a.name
), ranked AS (
    SELECT *, RANK() OVER (PARTITION BY country_code ORDER BY loss DESC) AS rnk FROM isp
)
SELECT country_code, asn, name, ROUND(loss::numeric, 2) AS avg_loss_pct
FROM ranked WHERE rnk = 1 ORDER BY avg_loss_pct DESC
```

| country_code | asn | name | avg_loss_pct |
|---|---|---|---|
| TJ | 64529 | Sample ISP AS64529 | 7.02 |
| UZ | 64527 | Sample ISP AS64527 | 5.83 |
| KG | 64515 | Sample ISP AS64515 | 5.09 |
| KZ | 64520 | Sample ISP AS64520 | 4.00 |

## Q4. Hour-of-day pattern (Bishkek time, UTC+6): is the evening slower?

```sql
SELECT EXTRACT(HOUR FROM h.ts AT TIME ZONE 'Asia/Bishkek') AS local_hour,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2)   AS avg_loss_pct
FROM ping_hourly h
GROUP BY local_hour
ORDER BY local_hour
```

| local_hour | avg_rtt_ms | avg_loss_pct |
|---|---|---|
| 0.00 | 84.90 | 2.03 |
| 1.00 | 81.70 | 1.99 |
| 2.00 | 77.80 | 2.04 |
| 3.00 | 73.40 | 2.01 |
| 4.00 | 73.50 | 2.06 |
| 5.00 | 73.40 | 2.01 |
| 6.00 | 73.40 | 2.01 |
| 7.00 | 73.60 | 2.05 |
| 8.00 | 73.40 | 2.01 |
| 9.00 | 73.50 | 2.01 |
| 10.00 | 73.40 | 2.03 |
| 11.00 | 73.50 | 2.06 |
| 12.00 | 73.60 | 2.03 |
| 13.00 | 73.40 | 2.02 |
| 14.00 | 78.10 | 2.07 |
| 15.00 | 81.70 | 2.00 |
| 16.00 | 85.00 | 2.07 |
| 17.00 | 87.00 | 2.01 |
| 18.00 | 87.60 | 1.95 |
| 19.00 | 86.90 | 2.03 |
| 20.00 | 84.90 | 2.04 |
| 21.00 | 81.70 | 1.97 |
| 22.00 | 77.80 | 2.01 |
| 23.00 | 73.50 | 2.06 |

## Q5. Does IXP membership go with lower latency? (unknown = not in PeeringDB)

```sql
SELECT CASE WHEN a.ixp_count IS NULL THEN 'unknown (not in PeeringDB)'
            WHEN a.ixp_count = 0 THEN '0 IXPs'
            WHEN a.ixp_count = 1 THEN '1 IXP'
            ELSE '2+ IXPs' END AS ixp_group,
       COUNT(DISTINCT a.asn) AS isps,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2)   AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY ixp_group
ORDER BY ixp_group
```

| ixp_group | isps | avg_rtt_ms | avg_loss_pct |
|---|---|---|---|
| 0 IXPs | 3 | 133.00 | 4.63 |
| 1 IXP | 6 | 100.60 | 3.57 |
| 2+ IXPs | 7 | 54.90 | 0.48 |
| unknown (not in PeeringDB) | 3 | 47.30 | 0.54 |

## Q6. Latency to each root server per country

```sql
SELECT p.country_code, t.name AS target,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN targets t USING (msm_id)
GROUP BY p.country_code, t.name
ORDER BY p.country_code, avg_rtt_ms
```

| country_code | target | avg_rtt_ms |
|---|---|---|
| KG | k.root-servers.net | 78.30 |
| KG | f.root-servers.net | 84.40 |
| KG | l.root-servers.net | 90.30 |
| KZ | k.root-servers.net | 53.80 |
| KZ | f.root-servers.net | 59.90 |
| KZ | l.root-servers.net | 65.80 |
| TJ | k.root-servers.net | 127.00 |
| TJ | f.root-servers.net | 133.00 |
| TJ | l.root-servers.net | 139.00 |
| UZ | k.root-servers.net | 91.90 |
| UZ | f.root-servers.net | 97.90 |
| UZ | l.root-servers.net | 103.90 |

## Q7. Most unstable ISPs (highest average jitter), top 10

```sql
SELECT a.asn, a.name, a.country_code,
       ROUND(AVG(h.jitter)::numeric, 2) AS avg_jitter_ms,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY a.asn, a.name, a.country_code
ORDER BY avg_jitter_ms DESC
LIMIT 10
```

| asn | name | country_code | avg_jitter_ms | avg_rtt_ms |
|---|---|---|---|---|
| 64529 | Sample ISP AS64529 | TJ | 11.96 | 161.30 |
| 64527 | Sample ISP AS64527 | UZ | 9.58 | 136.80 |
| 64515 | Sample ISP AS64515 | KG | 8.36 | 119.30 |
| 64520 | Sample ISP AS64520 | KZ | 7.18 | 106.50 |
| 64528 | Sample ISP AS64528 | TJ | 5.97 | 109.50 |
| 64525 | Sample ISP AS64525 | UZ | 5.97 | 101.10 |
| 64513 | Sample ISP AS64513 | KG | 5.39 | 89.00 |
| 64518 | Sample ISP AS64518 | KZ | 4.76 | 77.80 |
| 64530 | Sample ISP AS64530 | TJ | 3.59 | 100.10 |
| 64524 | Sample ISP AS64524 | UZ | 2.99 | 73.40 |

## Q8. Daily trend per country (is it getting better or worse?)

```sql
SELECT DATE(h.ts AT TIME ZONE 'Asia/Bishkek') AS day, p.country_code,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY day, p.country_code
ORDER BY day, p.country_code
```

| day | country_code | avg_rtt_ms |
|---|---|---|
| 2026-11-13 | KG | 83.20 |
| 2026-11-13 | KZ | 59.90 |
| 2026-11-13 | TJ | 133.40 |
| 2026-11-13 | UZ | 98.40 |
| 2026-11-14 | KG | 83.10 |
| 2026-11-14 | KZ | 59.80 |
| 2026-11-14 | TJ | 133.00 |
| 2026-11-14 | UZ | 97.90 |
| 2026-11-15 | KG | 83.00 |
| 2026-11-15 | KZ | 59.80 |
| 2026-11-15 | TJ | 133.00 |
| 2026-11-15 | UZ | 97.90 |
| 2026-11-16 | KG | 83.10 |
| 2026-11-16 | KZ | 59.80 |
| 2026-11-16 | TJ | 133.10 |
| 2026-11-16 | UZ | 97.80 |
| 2026-11-17 | KG | 84.40 |
| 2026-11-17 | KZ | 59.80 |
| 2026-11-17 | TJ | 133.10 |
| 2026-11-17 | UZ | 97.80 |
| 2026-11-18 | KG | 83.70 |
| 2026-11-18 | KZ | 60.10 |
| 2026-11-18 | TJ | 133.10 |
| 2026-11-18 | UZ | 97.80 |
| 2026-11-19 | KG | 83.10 |
| 2026-11-19 | KZ | 59.80 |
| 2026-11-19 | TJ | 133.00 |
| 2026-11-19 | UZ | 97.90 |
| 2026-11-20 | KG | 83.90 |
| 2026-11-20 | KZ | 59.70 |

## Q9. Hours with heavy loss (> 20%) per ISP

```sql
SELECT a.name, a.country_code, COUNT(*) AS bad_hours
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
WHERE h.loss_pct > 20
GROUP BY a.name, a.country_code
ORDER BY bad_hours DESC
LIMIT 10
```

| name | country_code | bad_hours |
|---|---|---|
| Sample ISP AS64515 | KG | 12 |
| Sample ISP AS64518 | KZ | 12 |
| Sample ISP AS64513 | KG | 6 |
| SAMPLE-ISP-64519 sample network | KZ | 5 |
| Sample ISP AS64529 | TJ | 2 |
| Sample ISP AS64520 | KZ | 1 |

## Q10. Which IXPs do the ISPs in each country use?

```sql
SELECT a.country_code, i.name AS ixp, i.city, COUNT(*) AS isps
FROM asn_ixp ai JOIN asns a USING (asn) JOIN ixps i USING (ix_id)
GROUP BY a.country_code, i.name, i.city
ORDER BY a.country_code, isps DESC
```

| country_code | ixp | city | isps |
|---|---|---|---|
| KG | Sample-IX Bishkek | Bishkek | 4 |
| KG | Sample-IX Frankfurt | Frankfurt | 2 |
| KZ | Sample-IX Almaty | Almaty | 5 |
| KZ | Sample-IX Frankfurt | Frankfurt | 3 |
| UZ | Sample-IX Tashkent | Tashkent | 4 |
| UZ | Sample-IX Frankfurt | Frankfurt | 2 |

## Q11. Data quality: probes with the fewest hours of data

```sql
SELECT p.probe_id, p.country_code, a.name, COUNT(*) AS hours
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY p.probe_id, p.country_code, a.name
ORDER BY hours
LIMIT 5
```

| probe_id | country_code | name | hours |
|---|---|---|---|
| 10021 | KZ | Sample ISP AS64520 | 2016 |
| 10026 | KZ | Sample ISP AS64522 | 2016 |
| 10037 | TJ | Sample ISP AS64529 | 2016 |
| 10015 | KZ | Sample ISP AS64518 | 2016 |
| 10030 | UZ | Sample ISP AS64524 | 2016 |
