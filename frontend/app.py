import os
import sqlite3
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh


# Page Configuration
st.set_page_config(page_title="📊 Binance Analytics Dashboard", layout="wide")
st.title("📈 Real-Time Binance Pair Analytics")

# Database Setup
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../data/ticks.db"))
if not os.path.exists(DB_PATH):
    st.error(f"❌ Database not found at: {DB_PATH}")
    st.stop()

# Sidebar Controls
st.sidebar.header("⚙️ Dashboard Controls")

timeframe = st.sidebar.selectbox("Select timeframe", ["1s", "1m", "5m"])
refresh_map = {"1s": 1000, "1m": 60000, "5m": 300000}
refresh_interval = refresh_map.get(timeframe, 1000)

alert_threshold = st.sidebar.slider("Alert when |Z-score| >", 1.0, 5.0, 2.0, 0.1)
show_adf = st.sidebar.checkbox("Show ADF p-values", value=True)
show_spread = st.sidebar.checkbox("Show Spread Chart", value=True)
download_enabled = st.sidebar.checkbox("Enable CSV Download", value=True)

# Auto-refresh dashboard
st_autorefresh(interval=refresh_interval, key="auto_refresh_key")

# Utility Function
def load_pair_analytics(timeframe):
    try:
        conn = sqlite3.connect(DB_PATH)
        query = """
            SELECT ts_utc, symbol_x, symbol_y, beta, correlation, spread, z_score, adf_p
            FROM pair_analytics
            WHERE timeframe = ?
            ORDER BY ts_utc DESC
            LIMIT 300;
        """
        df = pd.read_sql_query(query, conn, params=(timeframe,))
        conn.close()

        if df.empty:
            return pd.DataFrame()

        df["ts_utc"] = pd.to_datetime(df["ts_utc"], errors="coerce")
        df = df.sort_values("ts_utc").dropna(subset=["ts_utc"])
        return df

    except Exception as e:
        st.error(f"⚠️ Error loading data: {e}")
        return pd.DataFrame()

# Load Data
df = load_pair_analytics(timeframe)

if df.empty:
    st.warning("⚠️ No analytics available yet. Please run resampling and analytics pipeline.")
    st.stop()

sym_x, sym_y = df["symbol_x"].iloc[-1], df["symbol_y"].iloc[-1]
st.subheader(f"📊 Live Analytics: {sym_x} vs {sym_y} ({timeframe})")

# Latest Stats
latest = df.iloc[-1]
z_score = latest.get("z_score", np.nan)
beta = latest.get("beta", np.nan)
corr = latest.get("correlation", np.nan)
spread = latest.get("spread", np.nan)
adf_p = latest.get("adf_p", np.nan)

# Metrics Display
col1, col2, col3, col4 = st.columns(4)
col1.metric("Hedge Ratio (β)", f"{beta:.4f}")
col2.metric("Correlation", f"{corr:.4f}")
col3.metric("Z-Score", f"{z_score:.4f}")
if show_adf:
    col4.metric("ADF p-value", f"{adf_p:.4f}" if not np.isnan(adf_p) else "nan")

if abs(z_score) >= alert_threshold:
    st.error(f"🚨 ALERT: |Z-Score| ({z_score:.2f}) crossed threshold ({alert_threshold})!")
else:
    st.success(f"✅ Z-Score stable ({z_score:.2f}) within safe threshold ({alert_threshold})")


# Z-Score Chart
fig_z = go.Figure()
fig_z.add_trace(go.Scatter(
    x=df["ts_utc"],
    y=df["z_score"],
    mode="lines+markers",
    name="Z-Score",
    line=dict(color="royalblue", width=2)
))
fig_z.add_hline(y=alert_threshold, line_dash="dash", line_color="red")
fig_z.add_hline(y=-alert_threshold, line_dash="dash", line_color="red")
fig_z.update_layout(
    title="Z-Score Over Time",
    xaxis_title="Timestamp (UTC)",
    yaxis_title="Z-Score",
    template="plotly_dark",
    height=400
)
st.plotly_chart(fig_z, width="stretch")


# Spread Chart
if show_spread and "spread" in df.columns:
    fig_spread = go.Figure()
    fig_spread.add_trace(go.Scatter(
        x=df["ts_utc"],
        y=df["spread"],
        mode="lines",
        name="Spread",
        line=dict(color="lightgreen", width=2)
    ))
    fig_spread.update_layout(
        title="Spread Over Time",
        xaxis_title="Timestamp (UTC)",
        yaxis_title="Spread (Y - βX)",
        template="plotly_dark",
        height=400
    )
    st.plotly_chart(fig_spread, width="stretch")


# Correlation Chart
fig_corr = go.Figure()
fig_corr.add_trace(go.Scatter(
    x=df["ts_utc"],
    y=df["correlation"],
    mode="lines",
    name="Rolling Correlation",
    line=dict(color="orange", width=2)
))
fig_corr.update_layout(
    title="Rolling Correlation Over Time",
    xaxis_title="Timestamp (UTC)",
    yaxis_title="Correlation",
    template="plotly_dark",
    height=400
)
st.plotly_chart(fig_corr, width="stretch")


# Data Table & CSV Download
st.subheader("📋 Recent Analytics Data")
st.dataframe(df.tail(20), width="stretch")

if download_enabled and not df.empty:
    st.download_button(
        "⬇️ Download Full Analytics as CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"pair_analytics_{timeframe}.csv",
        mime="text/csv",
        key=f"download_{timeframe}"
    )

# Footer
st.caption(f"🔁 Auto-refresh every {refresh_interval/1000:.0f}s | DB Source: {DB_PATH}")
