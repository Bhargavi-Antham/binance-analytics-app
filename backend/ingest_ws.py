# backend/ingest_ws.py
import asyncio
import json
import sqlite3
import websockets
from datetime import datetime, timezone

DB_PATH = "../data/ticks.db"
SYMBOLS = ["BTCUSDT", "ETHUSDT"]  # can add more symbols here

# Database setup
def setup_database():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ticks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_utc TEXT,
            ts_ms INTEGER,
            symbol TEXT,
            price REAL,
            size REAL
        )
    """)
    conn.commit()
    conn.close()

# Insert tick data
def save_tick(symbol, price, qty, ts_ms):
    conn = sqlite3.connect(DB_PATH)
    ts_utc = datetime.utcfromtimestamp(ts_ms / 1000).replace(tzinfo=timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO ticks (ts_utc, ts_ms, symbol, price, size) VALUES (?, ?, ?, ?, ?)",
        (ts_utc, ts_ms, symbol, price, qty),
    )
    conn.commit()
    conn.close()

# WebSocket listener
async def listen_to_binance():
    streams = "/".join([f"{sym.lower()}@trade" for sym in SYMBOLS])
    url = f"wss://stream.binance.com:9443/stream?streams={streams}"

    print(f"🔗 Connecting to Binance streams: {SYMBOLS}")
    async with websockets.connect(url) as ws:
        while True:
            msg = await ws.recv()
            data = json.loads(msg)
            stream = data.get("stream", "")
            payload = data.get("data", {})
            if "p" in payload:
                symbol = payload["s"]
                price = float(payload["p"])
                qty = float(payload["q"])
                ts_ms = payload["T"]
                save_tick(symbol, price, qty, ts_ms)
                ts = datetime.utcfromtimestamp(ts_ms / 1000)
                print(f"[{ts}] {symbol:<8} Price: {price:<10} Qty: {qty}")

# Run the main loop
if __name__ == "__main__":
    setup_database()
    try:
        asyncio.run(listen_to_binance())
    except KeyboardInterrupt:
        print("\nStopped by user.")
