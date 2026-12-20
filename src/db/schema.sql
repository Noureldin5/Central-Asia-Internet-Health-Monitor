-- Central Asia Internet Health Monitor: PostgreSQL schema
-- Relational because the data is relational: probe -> ISP (ASN) -> IXPs, plus time-range queries.

DROP TABLE IF EXISTS anomalies, asn_clusters, forecasts, ping_hourly, asn_ixp, ixps, probes, targets, asns, countries CASCADE;

CREATE TABLE countries (
    country_code CHAR(2) PRIMARY KEY,
    name         TEXT NOT NULL
);

-- One row per ISP (autonomous system).
CREATE TABLE asns (
    asn          BIGINT PRIMARY KEY,
    country_code CHAR(2) NOT NULL REFERENCES countries(country_code),
    name         TEXT NOT NULL,
    name_source  TEXT NOT NULL CHECK (name_source IN ('peeringdb', 'iptoasn', 'asn_only')),
    in_peeringdb BOOLEAN NOT NULL,
    info_type    TEXT,
    ixp_count    INT              -- NULL = unknown (ISP not in PeeringDB), which is NOT the same as 0
);

CREATE TABLE probes (
    probe_id     INT PRIMARY KEY,
    asn          BIGINT NOT NULL REFERENCES asns(asn),
    country_code CHAR(2) NOT NULL REFERENCES countries(country_code),
    lat          DOUBLE PRECISION,
    lon          DOUBLE PRECISION,
    is_anchor    BOOLEAN NOT NULL DEFAULT FALSE
);

-- The ping targets: one RIPE Atlas built-in measurement per DNS root server.
CREATE TABLE targets (
    msm_id       INT PRIMARY KEY,
    name         TEXT NOT NULL,
    dst_addr     TEXT,            -- IPv4 address as text (simpler to load than INET)
    asn          BIGINT,          -- the root operator's ASN (from iptoasn), not linked to asns
    country_code TEXT
);

CREATE TABLE ixps (
    ix_id        INT PRIMARY KEY,
    name         TEXT NOT NULL,
    city         TEXT,
    country_code TEXT
);

-- Many-to-many: which ISP is connected to which internet exchange point.
CREATE TABLE asn_ixp (
    asn   BIGINT REFERENCES asns(asn),
    ix_id INT REFERENCES ixps(ix_id),
    PRIMARY KEY (asn, ix_id)
);

-- Main fact table: one row per probe, target and UTC hour.
CREATE TABLE ping_hourly (
    probe_id   INT NOT NULL REFERENCES probes(probe_id),
    msm_id     INT NOT NULL REFERENCES targets(msm_id),
    ts         TIMESTAMPTZ NOT NULL,
    median_rtt DOUBLE PRECISION,   -- NULL when every packet in the hour was lost
    p95_rtt    DOUBLE PRECISION,
    jitter     DOUBLE PRECISION,
    loss_pct   DOUBLE PRECISION NOT NULL CHECK (loss_pct BETWEEN 0 AND 100),
    n_results  INT NOT NULL,
    PRIMARY KEY (probe_id, msm_id, ts)
);
CREATE INDEX idx_ping_probe_ts ON ping_hourly (probe_id, ts);
CREATE INDEX idx_ping_ts ON ping_hourly (ts);

-- Mining outputs, so the Streamlit app only reads from the database.
CREATE TABLE forecasts (
    probe_id   INT REFERENCES probes(probe_id),
    msm_id     INT REFERENCES targets(msm_id),
    ts         TIMESTAMPTZ,
    actual     DOUBLE PRECISION,
    last_value DOUBLE PRECISION,
    same_hour_yesterday DOUBLE PRECISION,
    model      DOUBLE PRECISION,
    test_set   TEXT,             -- 'time' (last week) or 'unseen_probes'
    PRIMARY KEY (probe_id, msm_id, ts, test_set)
);

CREATE TABLE asn_clusters (
    unit_id     BIGINT,          -- ASN, or probe id when there are too few ASNs
    unit_type   TEXT,
    method      TEXT,            -- 'kmeans', 'dbscan' or 'country_baseline'
    cluster     INT,
    description TEXT,
    PRIMARY KEY (unit_id, unit_type, method)
);

CREATE TABLE anomalies (
    probe_id   INT REFERENCES probes(probe_id),
    msm_id     INT REFERENCES targets(msm_id),
    ts         TIMESTAMPTZ,
    median_rtt DOUBLE PRECISION,
    loss_pct   DOUBLE PRECISION,
    zscore_flag BOOLEAN,
    iforest_flag BOOLEAN,
    iforest_score DOUBLE PRECISION,
    PRIMARY KEY (probe_id, msm_id, ts)
);
