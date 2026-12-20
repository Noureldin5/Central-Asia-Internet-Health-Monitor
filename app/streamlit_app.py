"""Central Asia Internet Health Monitor: Streamlit dashboard.
Run from the project root:  streamlit run app/streamlit_app.py
Reads everything from PostgreSQL (DATABASE_URL), so run `make db` and `make mine` first.
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config  # noqa: E402

st.set_page_config(page_title="Central Asia Internet Health Monitor", layout="wide")


@st.cache_resource
def get_engine():
    return create_engine(config.DATABASE_URL)


@st.cache_data(ttl=600)
def q(sql, **params):
    with get_engine().connect() as con:
        return pd.read_sql(text(sql), con, params=params)


def page_map():
    st.header("Where the probes are")
    probes = q("""
        SELECT p.probe_id, p.country_code, p.asn, a.name AS isp, p.lat, p.lon,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY h.median_rtt) AS median_rtt,
               avg(h.loss_pct) AS loss_pct
        FROM probes p
        JOIN asns a ON a.asn = p.asn
        JOIN ping_hourly h ON h.probe_id = p.probe_id
        GROUP BY p.probe_id, p.country_code, p.asn, a.name, p.lat, p.lon""")
    c1, c2, c3 = st.columns(3)
    c1.metric("Probes", len(probes))
    c2.metric("ISPs (ASNs)", probes["asn"].nunique())
    c3.metric("Countries", probes["country_code"].nunique())
    fig = px.scatter_geo(probes, lat="lat", lon="lon", color="median_rtt", size_max=12,
                         hover_name="isp", hover_data=["probe_id", "country_code", "loss_pct"],
                         color_continuous_scale="Viridis", labels={"median_rtt": "median RTT, ms"})
    fig.update_geos(fitbounds="locations", showcountries=True)
    fig.update_layout(height=550, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, width="stretch")
    st.caption("Colour = median latency to the root DNS servers. Root servers are anycast, "
               "so latency also depends on which copy of the server a probe reaches.")


def page_explorer():
    st.header("Latency over time")
    countries = q("SELECT DISTINCT country_code FROM probes ORDER BY 1")["country_code"].tolist()
    cc = st.multiselect("Countries", countries, default=countries)
    level = st.radio("Group by", ["Country", "ISP"], horizontal=True)
    metric = st.selectbox("Metric", ["median_rtt", "p95_rtt", "jitter", "loss_pct"])
    if not cc:
        st.info("Pick at least one country.")
        return
    group = "p.country_code" if level == "Country" else "a.name"
    df = q(f"""
        SELECT date_trunc('day', h.ts) AS day, {group} AS grp, avg(h.{metric}) AS value
        FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
        WHERE p.country_code = ANY(:cc)
        GROUP BY 1, 2 ORDER BY 1""", cc=cc)
    st.plotly_chart(px.line(df, x="day", y="value", color="grp", labels={"value": metric, "grp": level}),
                    width="stretch")
    st.subheader("ISP table")
    st.dataframe(q("""
        SELECT a.name AS isp, a.asn, p.country_code, a.ixp_count,
               round(avg(h.median_rtt)::numeric, 1) AS avg_rtt_ms,
               round(avg(h.jitter)::numeric, 1) AS avg_jitter_ms,
               round(avg(h.loss_pct)::numeric, 2) AS avg_loss_pct
        FROM ping_hourly h JOIN probes p USING (probe_id) JOIN asns a ON a.asn = p.asn
        WHERE p.country_code = ANY(:cc)
        GROUP BY 1, 2, 3, 4 ORDER BY avg_loss_pct DESC""", cc=cc), width="stretch")
    st.caption("ixp_count empty = the ISP is not in PeeringDB, so the number of IXPs is unknown (not zero).")


def page_forecast():
    st.header("Forecast vs actual (next hour latency)")
    sets = {"Last 7 days": "time", "Probes never seen in training": "unseen_probes"}
    test_set = sets[st.radio("Test set", list(sets), horizontal=True)]
    scores = q("""
        SELECT 'Last value' AS model, avg(abs(actual - last_value)) AS mae,
               sqrt(avg(power(actual - last_value, 2))) AS rmse FROM forecasts WHERE test_set = :t AND last_value IS NOT NULL
        UNION ALL
        SELECT 'Same hour yesterday', avg(abs(actual - same_hour_yesterday)),
               sqrt(avg(power(actual - same_hour_yesterday, 2))) FROM forecasts WHERE test_set = :t AND same_hour_yesterday IS NOT NULL
        UNION ALL
        SELECT 'LightGBM', avg(abs(actual - model)), sqrt(avg(power(actual - model, 2))) FROM forecasts WHERE test_set = :t""",
               t=test_set)
    st.dataframe(scores.round(2), hide_index=True)
    st.caption("Lower is better. MAE and RMSE are in milliseconds. If LightGBM barely beats a baseline, that is the honest result.")
    series = q("SELECT DISTINCT probe_id, msm_id FROM forecasts WHERE test_set = :t ORDER BY 1, 2", t=test_set)
    probe = st.selectbox("Probe", sorted(series["probe_id"].unique()))
    msm = st.selectbox("Target (root server measurement)", sorted(series.loc[series["probe_id"] == probe, "msm_id"]))
    df = q("""SELECT ts, actual, model AS lightgbm, last_value, same_hour_yesterday FROM forecasts
              WHERE test_set = :t AND probe_id = :p AND msm_id = :m ORDER BY ts""", t=test_set, p=int(probe), m=int(msm))
    long = df.melt(id_vars="ts", var_name="series", value_name="rtt_ms")
    st.plotly_chart(px.line(long, x="ts", y="rtt_ms", color="series"), width="stretch")


def page_clusters():
    st.header("Clusters of ISPs")
    df = q("""SELECT c.unit_id, c.unit_type, c.method, c.cluster, c.description, a.name, a.asn
              FROM asn_clusters c LEFT JOIN asns a ON c.unit_type = 'asn' AND a.asn = c.unit_id""")
    if df.empty:
        st.info("Run `make mine` first.")
        return
    method = st.radio("Method", sorted(df["method"].unique()), horizontal=True)
    sub = df[df["method"] == method]
    feats = config.ROOT / "docs" / "results" / "cluster_units.csv"
    if feats.exists():
        units = pd.read_csv(feats)
        merged = units.merge(sub[["unit_id", "cluster", "description"]], on="unit_id")
        merged["cluster"] = merged["cluster"].astype(str)
        st.plotly_chart(px.scatter(merged, x="median_rtt", y="loss_pct", color="cluster", hover_data=["unit_id", "description"],
                                   log_x=True, labels={"median_rtt": "median RTT, ms (log)", "loss_pct": "loss %"}),
                        width="stretch")
    st.dataframe(sub.groupby(["cluster", "description"]).size().rename("members").reset_index(), hide_index=True)
    st.dataframe(sub[["unit_id", "name", "cluster", "description"]].sort_values("cluster"), hide_index=True,
                 width="stretch")
    st.caption("cluster = -1 in DBSCAN means noise: ISPs that don't fit any group.")


def page_anomalies():
    st.header("Unusual hours")
    df = q("""SELECT a.probe_id, a.msm_id, a.ts, a.median_rtt, a.loss_pct, a.zscore_flag, a.iforest_flag,
                     a.iforest_score, p.country_code, s.name AS isp
              FROM anomalies a JOIN probes p USING (probe_id) JOIN asns s ON s.asn = p.asn ORDER BY a.ts""")
    if df.empty:
        st.info("Run `make mine` first.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Flagged by z-score", int(df["zscore_flag"].sum()))
    c2.metric("Flagged by Isolation Forest", int(df["iforest_flag"].sum()))
    c3.metric("Flagged by both", int((df["zscore_flag"] & df["iforest_flag"]).sum()))
    df["flagged_by"] = df.apply(lambda r: "both" if r.zscore_flag and r.iforest_flag
                                else ("z-score" if r.zscore_flag else "Isolation Forest"), axis=1)
    st.plotly_chart(px.scatter(df, x="ts", y="median_rtt", color="flagged_by", hover_data=["probe_id", "isp", "loss_pct"],
                               labels={"median_rtt": "median RTT, ms"}), width="stretch")
    st.dataframe(df.drop(columns=["zscore_flag", "iforest_flag"]), hide_index=True, width="stretch")


PAGES = {"Map": page_map, "Latency over time": page_explorer, "Forecast": page_forecast,
         "Clusters": page_clusters, "Anomalies": page_anomalies}

st.sidebar.title("Internet Health Monitor")
st.sidebar.caption("Kyrgyzstan, Kazakhstan, Uzbekistan, Tajikistan. Data: RIPE Atlas, PeeringDB, iptoasn.")
choice = st.sidebar.radio("Page", list(PAGES))
try:
    PAGES[choice]()
except Exception as e:  # show a friendly message instead of a stack trace during the demo
    st.error(f"Could not load data: {e}. Is PostgreSQL running and loaded (`make db`, `make mine`)?")
