# backend/run_pipeline.py
import os
import time
import sqlite3
import pandas as pd
from compute_analytics import compute_pair_analytics

DB_PATH = "../data/ticks.db"

def get_symbols(conn):
    """Fetch available symbols from ticks table"""
    try:
        df = pd.read_sql_query("SELECT DISTINCT symbol FROM ticks;", conn)
        return df["symbol"].tolist()
    except Exception as e:
        print(f"⚠️ Error fetching symbols: {e}")
        return []


def run_full_pipeline():
    """Runs resampling + live analytics"""
    print("🚀 Starting full backend pipeline...")

    # Setup connection
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)

    symbols = get_symbols(conn)
    if len(symbols) < 2:
        print("⚠️ Need at least two symbols in ticks table.")
        return

    sym_x, sym_y = symbols[0], symbols[1]
    print(f"📡 Live analytics started for {sym_x}-{sym_y}")

    last_run = {"1s": 0, "1m": 0, "5m": 0, "resample": 0}

    while True:
        now = time.time()

        # 🔁 Step 1: Run resampling every 5 seconds
        if now - last_run["resample"] >= 5:
            print("\n🚀 Running data resampling...")
            os.system("python resample_ticks.py")  # ✅ same as your original
            last_run["resample"] = now

        # 📊 Step 2: Run 1s analytics
        if now - last_run["1s"] >= 1:
            compute_pair_analytics(conn, sym_x, sym_y, timeframe="1s")
            last_run["1s"] = now

        # 📊 Step 3: Run 1m analytics
        if now - last_run["1m"] >= 60:
            compute_pair_analytics(conn, sym_x, sym_y, timeframe="1m")
            last_run["1m"] = now

        # 📊 Step 4: Run 5m analytics
        if now - last_run["5m"] >= 300:
            compute_pair_analytics(conn, sym_x, sym_y, timeframe="5m")
            last_run["5m"] = now

        # 💤 Avoid CPU spikes
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        run_full_pipeline()
    except KeyboardInterrupt:
        print("\nLive analytics stopped manually.")
