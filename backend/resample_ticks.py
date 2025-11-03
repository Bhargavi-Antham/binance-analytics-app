import sqlite3
import pandas as pd
import numpy as np
from datetime import timezone

DB_PATH = "../data/ticks.db"

# Load raw ticks for each symbol
def load_ticks(conn, symbol):
    query = "SELECT * FROM ticks WHERE symbol=? ORDER BY ts_utc ASC"
    df = pd.read_sql_query(query, conn, params=(symbol,))
    if df.empty:
        return pd.DataFrame()

    # Convert timestamps safely to UTC
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True, errors="coerce")
    df = df.dropna(subset=["ts_utc"])
    return df


# Resample ticks into OHLC bars
def resample_ticks(df, timeframe):
    if df.empty:
        return pd.DataFrame()

    df = df.set_index("ts_utc")

    # Timeframe mapping
    tf_map = {"1s": "1s", "1m": "1min", "5m": "5min"}
    rule = tf_map.get(timeframe, timeframe)

    # OHLC and volume
    ohlc = (
        df["price"]
        .resample(rule)
        .ohlc()
        .dropna()
        .rename(
            columns={
                "open": "open_price",
                "high": "high_price",
                "low": "low_price",
                "close": "close_price",
            }
        )
    )

    vol = df["size"].resample(rule).sum().rename("volume")
    resampled = pd.concat([ohlc, vol], axis=1).dropna().reset_index()

    # Keep consistent UTC timestamps
    resampled["ts_utc"] = pd.to_datetime(resampled["ts_utc"], utc=True, errors="coerce")

    return resampled


# Save resampled bars to database
def save_bars(conn, df, symbol, timeframe):
    if df.empty:
        print(f" No new bars for {symbol} ({timeframe})")
        return 0

    table_name = f"bars_{timeframe}"

    # Create table if not exists (exact schema compute_analytics expects)
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {table_name} (
            ts_utc TEXT,
            symbol TEXT,
            open_price REAL,
            high_price REAL,
            low_price REAL,
            close_price REAL,
            volume REAL,
            PRIMARY KEY (ts_utc, symbol)
        )
    """)

    # Add symbol column
    df["symbol"] = symbol

    # Convert timestamps to string format compatible with analytics
    df["ts_utc"] = df["ts_utc"].dt.strftime("%Y-%m-%dT%H:%M:%S.%f+0000")

    # Avoid duplicates
    existing = pd.read_sql_query(
        f"SELECT ts_utc FROM {table_name} WHERE symbol=?;", conn, params=(symbol,)
    )
    existing_ts = set(existing["ts_utc"].tolist())
    df = df[~df["ts_utc"].isin(existing_ts)]

    if not df.empty:
        df.to_sql(table_name, conn, if_exists="append", index=False)
        last_ts = pd.to_datetime(df["ts_utc"].iloc[-1], utc=True, errors="coerce")
        latest_str = last_ts.strftime("%Y-%m-%dT%H:%M:%S.%f+0000") if pd.notna(last_ts) else "unknown"
        print(f"{symbol:<8} → {timeframe}: {len(df)} new bars saved (latest @ {latest_str})")
        return len(df)
    else:
        print(f"No new bars for {symbol} ({timeframe}) after filtering.")
        return 0


# Main function: resample for all available symbols
def resample_all_symbols(timeframe):
    conn = sqlite3.connect(DB_PATH)
    try:
        symbols = pd.read_sql_query("SELECT DISTINCT symbol FROM ticks;", conn)["symbol"].tolist()
    except Exception as e:
        print(f"⚠️ Error reading symbols: {e}")
        conn.close()
        return False

    if not symbols:
        print("⚠️ No symbols found in ticks table.")
        conn.close()
        return False

    print(f"\n📊 Resampling timeframe: {timeframe}")
    print(f"📊 Found symbols: {symbols}")

    total_new = 0
    for sym in symbols:
        try:
            df_ticks = load_ticks(conn, sym)
            if df_ticks.empty:
                continue

            bars = resample_ticks(df_ticks, timeframe)
            total_new += save_bars(conn, bars, sym, timeframe)

        except Exception as e:
            print(f"❌ Error resampling {sym} ({timeframe}): {e}")

    conn.commit()
    conn.close()

    if total_new == 0:
        print(f"⏸ No new {timeframe} bars created this cycle.")
        return False
    return True

# Entry Point
if __name__ == "__main__":
    for tf in ["1s", "1m", "5m"]:
        resample_all_symbols(tf)
