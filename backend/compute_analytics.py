import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from statsmodels.regression.linear_model import OLS
from statsmodels.tools import add_constant
from statsmodels.tsa.stattools import adfuller

DB_PATH = "../data/ticks.db"

# Load bars
def load_bars(conn, symbol, timeframe, limit=30):
    table = f"bars_{timeframe}"
    #"symmbol" → "symbol"
    query = f"SELECT ts_utc, close_price FROM {table} WHERE symbol=? ORDER BY ts_utc DESC LIMIT ?"
    try:
        df = pd.read_sql_query(query, conn, params=(symbol, limit))
    except Exception as e:
        print(f"⚠️ Missing table {table} for {symbol}: {e}")
        return pd.DataFrame()
    if df.empty:
        return pd.DataFrame()
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True, errors="coerce")
    df = df.dropna(subset=["ts_utc"]).set_index("ts_utc").sort_index()
    print(f"📊 Loaded {len(df)} bars for {symbol} ({timeframe})")
    return df

# Compute analytics for a pair
def compute_pair_analytics(conn, sym_x, sym_y, timeframe="1m"):
    window_sizes = {"1s": 60, "1m": 5, "5m": 5}
    limit = window_sizes.get(timeframe, 10)

    df_x = load_bars(conn, sym_x, timeframe, limit)
    df_y = load_bars(conn, sym_y, timeframe, limit)

    if df_x.empty or df_y.empty:
        print(f"⚠️ No bars for {sym_x}-{sym_y} ({timeframe})")
        return

    df = pd.merge(df_x, df_y, left_index=True, right_index=True, suffixes=("_x", "_y"))
    if df.empty:
        print(f"⚠️ No overlapping timestamps for {sym_x}-{sym_y} ({timeframe})")
        return

    latest_ts = df.index[-1].strftime("%Y-%m-%dT%H:%M:%S.%f%z")

    # Ensure pair_analytics table exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pair_analytics (
            ts_utc TEXT,
            symbol_x TEXT,
            symbol_y TEXT,
            timeframe TEXT,
            beta REAL,
            correlation REAL,
            spread REAL,
            z_score REAL,
            adf_p REAL,
            PRIMARY KEY (ts_utc, symbol_x, symbol_y, timeframe)
        )
    """)

    # delete previous entry for same timestamp
    conn.execute("""
        DELETE FROM pair_analytics
        WHERE ts_utc=? AND symbol_x=? AND symbol_y=? AND timeframe=?;
    """, (latest_ts, sym_x, sym_y, timeframe))

    beta = corr = z_latest = spread_latest = 0.0
    adf_p = np.nan

    try:
        if len(df) >= 3:
            X = add_constant(df["close_price_x"])
            y = df["close_price_y"]
            model = OLS(y, X).fit()
            beta = float(model.params["close_price_x"])
            corr = df["close_price_x"].corr(df["close_price_y"])

            spread = y - beta * df["close_price_x"]
            spread_std = spread.std() or 1.0
            z_latest = float(((spread - spread.mean()) / spread_std).iloc[-1])
            spread_latest = float(spread.iloc[-1])

            try:
                maxlag = max(0, min(1, len(spread)//2 - 2))
                adf_p = adfuller(spread, maxlag=maxlag, autolag=None)[1]
            except Exception:
                adf_p = np.nan
        else:
            print(f"⚠️ Not enough bars ({len(df)}) for {sym_x}-{sym_y} ({timeframe})")
    except Exception:
        return

    record = {
        "ts_utc": latest_ts,
        "symbol_x": sym_x,
        "symbol_y": sym_y,
        "timeframe": timeframe,
        "beta": beta,
        "correlation": corr,
        "spread": spread_latest,
        "z_score": z_latest,
        "adf_p": adf_p,
    }
    pd.DataFrame([record]).to_sql("pair_analytics", conn, if_exists="append", index=False)

    adf_str = f"{adf_p:.4f}" if not np.isnan(adf_p) else "nan"
    print(f"✅ Saved analytics for {sym_x}-{sym_y} @ {latest_ts} ({timeframe}) | "
          f"β={beta:.4f}, corr={corr:.4f}, spread={spread_latest:.4f}, z={z_latest:.4f}, adf_p={adf_str}")

# Run for all pairs and all timeframes
def run_all_analytics():
    conn = sqlite3.connect(DB_PATH)
    try:
        symbols = pd.read_sql_query("SELECT DISTINCT symbol FROM ticks;", conn)["symbol"].tolist()
    except Exception as e:
        print(f"⚠️ No ticks table: {e}")
        conn.close()
        return

    if len(symbols) < 2:
        print("⚠️ Not enough symbols in ticks table.")
        conn.close()
        return

    print("\n📈 Computing analytics...")
    for tf in ["1s", "1m", "5m"]:
        print(f"\n📈 Computing analytics for pair: {symbols[0]} vs {symbols[1]} ({tf})")
        compute_pair_analytics(conn, symbols[0], symbols[1], timeframe=tf)

    conn.commit()
    conn.close()
    print("\n✨ Incremental analytics computation completed successfully.")


if __name__ == "__main__":
    run_all_analytics()
