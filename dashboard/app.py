import os
import pandas as pd
import psycopg2
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

POLLUTANTS = ["pm10", "pm25", "co", "no2", "o3"]

st.set_page_config(page_title="Nigeria Air Quality", layout="wide")


@st.cache_data(ttl=600)
def load_data():
    conn = psycopg2.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.name AS city, m.measured_at, m.pm10, m.pm25, m.co, m.no2, m.o3
                FROM measurements m
                JOIN cities c USING (city_id)
                ORDER BY m.measured_at
                """
            )
            rows = cur.fetchall()
            columns = [d[0] for d in cur.description]
    finally:
        conn.close()

    df = pd.DataFrame(rows, columns=columns)
    for col in POLLUTANTS:
        df[col] = pd.to_numeric(df[col])
    return df


df = load_data()

st.title("Air quality in Nigerian cities")
st.caption("Source: Open-Meteo modeled air quality data (model estimates, not ground sensors)")

col1, col2, col3 = st.columns(3)
col1.metric("Cities", df["city"].nunique())
col2.metric("Hourly readings", f"{len(df):,}")
col3.metric(
    "Data range",
    f"{df['measured_at'].min():%d %b} to {df['measured_at'].max():%d %b %Y}",
)

st.subheader("Daily average PM2.5 by city (µg/m³)")
daily = (
    df.assign(day=df["measured_at"].dt.date)
    .groupby(["day", "city"])["pm25"]
    .mean()
    .unstack("city")
)
st.line_chart(daily)
WHO_GUIDELINE_PM25 = 15  # WHO 24-hour PM2.5 guideline, µg/m3; verify against who.int before presenting

st.divider()
st.subheader("Explore one city")

city = st.selectbox("City", sorted(df["city"].unique()))
city_df = df[df["city"] == city]

c1, c2 = st.columns(2)

with c1:
    st.caption("Hourly PM2.5")
    st.line_chart(city_df.set_index("measured_at")["pm25"])

with c2:
    st.caption("Average PM2.5 by hour of day")
    by_hour = city_df.assign(hour=city_df["measured_at"].dt.hour).groupby("hour")["pm25"].mean()
    st.bar_chart(by_hour)

st.divider()
st.subheader("City comparison")

rank = (
    df.groupby("city")
    .agg(
        avg_pm25=("pm25", "mean"),
        days_over_guideline=(
            "pm25",
            lambda s: (
                s.groupby(df.loc[s.index, "measured_at"].dt.date).mean() > WHO_GUIDELINE_PM25
            ).sum(),
        ),
    )
    .round(1)
    .sort_values("avg_pm25", ascending=False)
)
st.caption(f"Days with daily-average PM2.5 above the WHO guideline ({WHO_GUIDELINE_PM25} µg/m³)")
rank_display = rank.rename(columns={
    "avg_pm25": "Average PM2.5 (µg/m³)",
    "days_over_guideline": f"Days above WHO guideline ({WHO_GUIDELINE_PM25} µg/m³)",
})
st.dataframe(rank_display, use_container_width=True)