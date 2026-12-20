-- name: Q1. Probes, ISPs and hourly rows per country
SELECT c.country_code, c.name,
       COUNT(DISTINCT p.probe_id) AS probes,
       COUNT(DISTINCT p.asn)      AS isps,
       COUNT(h.*)                 AS hourly_rows
FROM countries c
LEFT JOIN probes p USING (country_code)
LEFT JOIN ping_hourly h ON h.probe_id = p.probe_id
GROUP BY c.country_code, c.name
ORDER BY probes DESC;

-- name: Q2. Typical latency and loss per country (median of hourly medians)
SELECT p.country_code,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.median_rtt)::numeric, 1) AS median_rtt_ms,
       ROUND(AVG(h.jitter)::numeric, 2)   AS avg_jitter_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2) AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY p.country_code
ORDER BY median_rtt_ms;

-- name: Q3. Worst ISP by packet loss in each country
WITH isp AS (
    SELECT p.country_code, a.asn, a.name, AVG(h.loss_pct) AS loss
    FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
    GROUP BY p.country_code, a.asn, a.name
), ranked AS (
    SELECT *, RANK() OVER (PARTITION BY country_code ORDER BY loss DESC) AS rnk FROM isp
)
SELECT country_code, asn, name, ROUND(loss::numeric, 2) AS avg_loss_pct
FROM ranked WHERE rnk = 1 ORDER BY avg_loss_pct DESC;

-- name: Q4. Hour-of-day pattern in each country's local time: is the evening slower?
-- KG is UTC+6; KZ (since March 2024), UZ and TJ are UTC+5.
SELECT EXTRACT(HOUR FROM h.ts AT TIME ZONE CASE p.country_code
           WHEN 'KG' THEN 'Asia/Bishkek' WHEN 'KZ' THEN 'Asia/Almaty'
           WHEN 'UZ' THEN 'Asia/Tashkent' ELSE 'Asia/Dushanbe' END) AS local_hour,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2)   AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY local_hour
ORDER BY local_hour;

-- name: Q5. Does IXP membership go with lower latency? (unknown = not in PeeringDB)
SELECT CASE WHEN a.ixp_count IS NULL THEN 'unknown (not in PeeringDB)'
            WHEN a.ixp_count = 0 THEN '0 IXPs'
            WHEN a.ixp_count = 1 THEN '1 IXP'
            ELSE '2+ IXPs' END AS ixp_group,
       COUNT(DISTINCT a.asn) AS isps,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
       ROUND(AVG(h.loss_pct)::numeric, 2)   AS avg_loss_pct
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY ixp_group
ORDER BY ixp_group;

-- name: Q6. Latency to each root server per country
SELECT p.country_code, t.name AS target,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN targets t USING (msm_id)
GROUP BY p.country_code, t.name
ORDER BY p.country_code, avg_rtt_ms;

-- name: Q7. Most unstable ISPs (highest average jitter), top 10
SELECT a.asn, a.name, a.country_code,
       ROUND(AVG(h.jitter)::numeric, 2) AS avg_jitter_ms,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY a.asn, a.name, a.country_code
ORDER BY avg_jitter_ms DESC
LIMIT 10;

-- name: Q8. Daily trend per country (is it getting better or worse?)
SELECT DATE(h.ts AT TIME ZONE 'Asia/Bishkek') AS day, p.country_code,
       ROUND(AVG(h.median_rtt)::numeric, 1) AS avg_rtt_ms
FROM ping_hourly h JOIN probes p USING (probe_id)
GROUP BY day, p.country_code
ORDER BY day, p.country_code;

-- name: Q9. Hours with heavy loss (> 20%) per ISP
SELECT a.name, a.country_code, COUNT(*) AS bad_hours
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
WHERE h.loss_pct > 20
GROUP BY a.name, a.country_code
ORDER BY bad_hours DESC
LIMIT 10;

-- name: Q10. Which IXPs do the ISPs in each country use?
SELECT a.country_code, i.name AS ixp, i.city, COUNT(*) AS isps
FROM asn_ixp ai JOIN asns a USING (asn) JOIN ixps i USING (ix_id)
GROUP BY a.country_code, i.name, i.city
ORDER BY a.country_code, isps DESC;

-- name: Q11. Data quality: probes with the fewest hours of data
SELECT p.probe_id, p.country_code, a.name, COUNT(*) AS hours
FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
GROUP BY p.probe_id, p.country_code, a.name
ORDER BY hours
LIMIT 5;
