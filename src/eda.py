"""EDA charts (Plotly), saved as HTML files in docs/eda/. The notebook notebooks/01_eda.ipynb runs the same code.
Run: python -m src.eda
"""
import pandas as pd
import plotly.express as px

from src import config
from src.mining.data import load_hourly

OUT = config.ROOT / "docs" / "eda"


def charts(df):
    df = df.copy()
    # local time per country: KG is UTC+6, KZ/UZ/TJ are UTC+5
    tz = {"KG": "Asia/Bishkek", "KZ": "Asia/Almaty", "UZ": "Asia/Tashkent", "TJ": "Asia/Dushanbe"}
    df["local_hour"] = df["ts"].dt.hour
    for cc, zone in tz.items():
        m = df["country_code"] == cc
        df.loc[m, "local_hour"] = df.loc[m, "ts"].dt.tz_convert(zone).dt.hour
    df["day"] = df["ts"].dt.tz_convert("Asia/Bishkek").dt.date
    yield "01_rtt_distribution_by_country", px.box(
        df, x="country_code", y="median_rtt", points=False, log_y=True,
        title="Hourly median RTT by country (log scale)", labels={"median_rtt": "median RTT, ms"})
    yield "02_loss_distribution", px.histogram(
        df, x="loss_pct", color="country_code", nbins=50, log_y=True, barmode="overlay",
        title="Packet loss per hour (log count): most hours lose nothing")
    hourly = df.groupby(["country_code", "local_hour"], as_index=False)["median_rtt"].mean()
    yield "03_hour_of_day", px.line(hourly, x="local_hour", y="median_rtt", color="country_code", markers=True,
                                    title="Average latency by hour of day (local time)")
    daily = df.groupby(["country_code", "day"], as_index=False)["median_rtt"].median()
    yield "04_daily_trend", px.line(daily, x="day", y="median_rtt", color="country_code",
                                    title="Daily median latency per country")
    isp = df.groupby(["asn", "country_code"], as_index=False).agg(rtt=("median_rtt", "median"),
                                                                   jitter=("jitter", "mean"), loss=("loss_pct", "mean"))
    yield "05_isp_scatter", px.scatter(isp, x="rtt", y="loss", size="jitter", color="country_code",
                                       hover_data=["asn"], title="ISPs: latency vs loss (size = jitter)")
    corr = df[["median_rtt", "p95_rtt", "jitter", "loss_pct"]].corr()
    yield "06_correlation", px.imshow(corr, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu_r",
                                      title="Correlation between hourly metrics")
    cov = df.groupby("probe_id")["ts"].nunique() / df["ts"].nunique()
    yield "07_coverage", px.histogram(cov, nbins=20, title="Share of hours with data, per probe (after cleaning)",
                                      labels={"value": "coverage"})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_hourly()
    for name, fig in charts(df):
        fig.write_html(OUT / f"{name}.html", include_plotlyjs="cdn")
        print(f"  {name}.html")


if __name__ == "__main__":
    main()
