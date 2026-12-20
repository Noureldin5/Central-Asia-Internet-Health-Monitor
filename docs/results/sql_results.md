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
| KZ | Kazakhstan | 98 | 27 | 196755 |
| TJ | Tajikistan | 22 | 9 | 43716 |
| KG | Kyrgyzstan | 21 | 12 | 42292 |
| UZ | Uzbekistan | 16 | 8 | 31671 |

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
| KG | 10.60 | 1.67 | 0.51 |
| KZ | 19.70 | 1.14 | 0.47 |
| UZ | 66.40 | 2.36 | 0.88 |
| TJ | 67.70 | 1.41 | 1.00 |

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
| KZ | 21282 | KazNIC Semey | 15.24 |
| TJ | 24722 | Babilon-T | 2.67 |
| KG | 50223 | Alfa Telecom | 2.50 |
| UZ | 8193 | BRM-AS "Uzbektelekom" Joint Stock Company | 1.72 |

## Q4. Hour-of-day pattern in each country's local time: is the evening slower?

```sql
-- KG is UTC+6; KZ (since March 2024), UZ and TJ are UTC+5.
SELECT EXTRACT(HOUR FROM h.ts AT TIME ZONE CASE p.country_code
           WHEN 'KG' THEN 'Asia/Bishkek' WHEN 'KZ' THEN 'Asia/Almaty'
           WHEN 'UZ' THEN 'Asia/Tashkent' ELSE 'Asia/Dushanbe' END) AS local_hour,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2)   AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY local_hour
ORDER BY local_hour
```

| local_hour | avg_rtt_ms | avg_loss_pct |
|---|---|---|
| 0.00 | 29.70 | 0.62 |
| 1.00 | 29.70 | 0.66 |
| 2.00 | 29.60 | 0.60 |
| 3.00 | 29.30 | 0.55 |
| 4.00 | 29.20 | 0.50 |
| 5.00 | 29.20 | 0.56 |
| 6.00 | 29.30 | 0.49 |
| 7.00 | 29.30 | 0.53 |
| 8.00 | 29.30 | 0.54 |
| 9.00 | 29.40 | 0.56 |
| 10.00 | 29.70 | 0.55 |
| 11.00 | 29.80 | 0.57 |
| 12.00 | 29.90 | 0.63 |
| 13.00 | 29.90 | 0.59 |
| 14.00 | 29.80 | 0.62 |
| 15.00 | 29.90 | 0.63 |
| 16.00 | 29.90 | 0.63 |
| 17.00 | 30.20 | 0.62 |
| 18.00 | 30.40 | 0.65 |
| 19.00 | 30.70 | 0.64 |
| 20.00 | 31.00 | 0.61 |
| 21.00 | 31.20 | 0.63 |
| 22.00 | 30.90 | 0.57 |
| 23.00 | 30.20 | 0.53 |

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
| 0 IXPs | 14 | 29.90 | 0.36 |
| 1 IXP | 16 | 35.90 | 0.85 |
| 2+ IXPs | 14 | 26.10 | 0.61 |
| unknown (not in PeeringDB) | 12 | 30.80 | 0.45 |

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
| KG | k.root-servers.net | 6.80 |
| KG | f.root-servers.net | 27.30 |
| KG | l.root-servers.net | 32.80 |
| KZ | k.root-servers.net | 19.00 |
| KZ | l.root-servers.net | 20.40 |
| KZ | f.root-servers.net | 23.90 |
| TJ | k.root-servers.net | 25.60 |
| TJ | f.root-servers.net | 25.90 |
| TJ | l.root-servers.net | 97.40 |
| UZ | k.root-servers.net | 51.30 |
| UZ | f.root-servers.net | 74.20 |
| UZ | l.root-servers.net | 77.10 |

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
| 48716 | PS Internet Company Network | KZ | 11.44 | 3.00 |
| 50223 | Alfa Telecom | KG | 8.44 | 43.10 |
| 50053 | VDSKA-AS Anton Levin | KG | 6.14 | 28.20 |
| 39568 | ASIA WIRELESS | UZ | 3.67 | 101.10 |
| 58061 | Scalaxy | KZ | 3.64 | 14.40 |
| 207154 | PE Luseya Plyus | UZ | 3.08 | 93.20 |
| 60930 | signaltelecom-tel Signal Telecom LLP | KZ | 3.00 | 22.20 |
| 12997 | Kyrgyztelecom | KG | 2.96 | 7.90 |
| 28910 | Uzbektelekom | UZ | 2.78 | 90.70 |
| 47139 | INDIGO TAJIKISTAN | TJ | 2.61 | 50.40 |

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
| 2026-11-22 | KG | 24.30 |
| 2026-11-22 | KZ | 22.00 |
| 2026-11-22 | TJ | 56.10 |
| 2026-11-22 | UZ | 63.30 |
| 2026-11-23 | KG | 25.70 |
| 2026-11-23 | KZ | 21.90 |
| 2026-11-23 | TJ | 52.90 |
| 2026-11-23 | UZ | 63.00 |
| 2026-11-24 | KG | 23.60 |
| 2026-11-24 | KZ | 21.50 |
| 2026-11-24 | TJ | 51.50 |
| 2026-11-24 | UZ | 63.60 |
| 2026-11-25 | KG | 24.20 |
| 2026-11-25 | KZ | 20.50 |
| 2026-11-25 | TJ | 51.70 |
| 2026-11-25 | UZ | 65.00 |
| 2026-11-26 | KG | 25.10 |
| 2026-11-26 | KZ | 20.60 |
| 2026-11-26 | TJ | 50.60 |
| 2026-11-26 | UZ | 65.40 |
| 2026-11-27 | KG | 26.90 |
| 2026-11-27 | KZ | 21.90 |
| 2026-11-27 | TJ | 48.20 |
| 2026-11-27 | UZ | 67.00 |
| 2026-11-28 | KG | 24.10 |
| 2026-11-28 | KZ | 20.50 |
| 2026-11-28 | TJ | 46.40 |
| 2026-11-28 | UZ | 69.20 |
| 2026-11-29 | KG | 25.80 |
| 2026-11-29 | KZ | 20.50 |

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
| KazNIC Semey | KZ | 607 |
| Babilon-T | TJ | 268 |
| BRM-AS "Uzbektelekom" Joint Stock Company | UZ | 217 |
| Megaline Ltd. | KG | 113 |
| INDIGO TAJIKISTAN | TJ | 92 |
| Kazakhtelecom | KZ | 55 |
| Alfa Telecom | KG | 54 |
| Eastera Co. Ltd. | TJ | 31 |
| KCell JSC | KZ | 30 |
| Babilon-Mobile | TJ | 27 |

## Q10. Which IXPs do the ISPs in each country use?

```sql
SELECT a.country_code, i.name AS ixp, i.city, COUNT(*) AS isps
FROM asn_ixp ai JOIN asns a USING (asn) JOIN ixps i USING (ix_id)
GROUP BY a.country_code, i.name, i.city
ORDER BY a.country_code, isps DESC
```

| country_code | ixp | city | isps |
|---|---|---|---|
| KG | KG-IX Bishkek | Bishkek | 7 |
| KG | SR-IX | Bishkek | 1 |
| KG | Global-IX | Amsterdam | 1 |
| KG | MSK-IX Moscow | Moscow | 1 |
| KZ | KAZ-GOV-IX Astana | Astana | 6 |
| KZ | KAZ-GOV-IX Almaty | Almaty | 6 |
| KZ | KAZ-IX | Karaganda | 4 |
| KZ | KazNIX | Semey | 4 |
| KZ | MSK-IX Moscow | Moscow | 3 |
| KZ | KAZ-GOV-IX Pavlodar | Pavlodar | 3 |
| KZ | KAZ-GOV-IX Semey | Semey | 3 |
| KZ | KAZ-GOV-IX Aqtobe | Aqtobe | 2 |
| KZ | KAZ-GOV-IX Atyrau | Atyrau | 2 |
| KZ | KAZ-GOV-IX Qaraganda | Qaraganda | 2 |
| KZ | KAZ-GOV-IX Shymkent | Shymkent | 2 |
| KZ | KAZ-GOV-IX Kokshetau | Kokshetau | 2 |
| KZ | KAZ-GOV-IX Qyzylorda | Qyzylorda | 2 |
| KZ | GNM-IX | Amsterdam, Frankfurt, London, Paris, Marseille, Stockholm, Helsinki, Warsaw, Vienna, Budapest, Sofia and more across of 80+ PoPs | 2 |
| KZ | KAZ-GOV-IX Qostanay | Qostanay | 1 |
| KZ | DE-CIX Frankfurt | Frankfurt | 1 |
| KZ | KAZ-GOV-IX Taldyqorgan | Taldyqorgan | 1 |
| KZ | Eurasia Peering IX | Moscow | 1 |
| KZ | Speed-IX | Dronten | 1 |
| KZ | ERA-IX Frankfurt | Frankfurt | 1 |
| KZ | PITER-IX Moscow | Moscow | 1 |
| KZ | ERA-IX Amsterdam | Amsterdam | 1 |
| KZ | PITER-IX Saint-Petersburg | Saint-Petersburg | 1 |
| KZ | KAZ-GOV-IX Aqtau | Aqtau | 1 |
| TJ | TJ-IX | Dushanbe | 9 |
| TJ | MSK-IX Moscow | Moscow | 1 |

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
| 64045 | UZ | BRM-AS "Uzbektelekom" Joint Stock Company | 1449 |
| 64038 | TJ | Tojiktelecom | 1623 |
| 61065 | KZ | AirAstanaAS Air Astana JSC | 1746 |
| 1019216 | KZ | NLS Kazakhstan | 1788 |
| 65452 | TJ | Telecomm Technology | 1851 |
