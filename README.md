# Binance Real-Time Analytics Dashboard

A modular end-to-end analytics system that streams live tick data from Binance, resamples and computes quantitative metrics (hedge ratio, correlation, spread, z-score, ADF), and presents results in a real-time interactive dashboard.


## Features Overview

**Live WebSocket Ingestion** : Streams Binance trade ticks in real time.
**Data Storage (SQLite)** : Persists tick data and resampled OHLC bars.
**Resampling** : Converts ticks to 1s, 1m, and 5m OHLC bars.
**Analytics** : Computes hedge ratio (β), spread, z-score, correlation, and ADF tests.
**Live Pipeline** : Continuously refreshes data and recomputes analytics in near-real-time.
**Interactive Streamlit Dashboard** : Visualizes z-score, correlation, spread, and key metrics.
**Alert System** : Highlights when z-score exceeds user-defined thresholds.
**CSV Export** : Download recent analytics data directly from the dashboard.

##  System Architecture

Binance WebSocket (Live Trade Stream) 
        |
        ▼
    ingest_ws.py
        │
        ▼
Stores tick data in SQLite (ticks.db)
        │
        ▼
resample_ticks.py  (1s / 1m / 5m OHLC) 
        │
        ▼
compute_analytics.py (β, z, corr, ADF) 
        │
        ▼
run_pipeline.py    
        │
        ▼
Streamlit UI (app.py frontend)  

## Installation & Setup
#### Create Virtual Environment
python -m venv venv
source venv/bin/activate

#### Install Dependencies
pip install -r requirements.txt

## Running the App
#### Step 1: Start Binance WebSocket Ingestion
python backend/ingest_ws.py

This continuously streams live tick data and stores it in data/ticks.db.

#### Step 2: Start the Real-Time Analytics Pipeline
python backend/run_pipeline.py

This performs resampling (1s, 1m, 5m) and computes pair analytics (β, correlation, z-score, ADF).

#### Step 3: Launch the Streamlit Dashboard
streamlit run frontend/app.py

Open http://localhost:8501 to view live charts, metrics, and download CSVs.


## Analytics Explanation
**Hedge Ratio (β)** : Estimated via OLS regression between two asset prices.
**Spread** : Residual difference between paired prices (Y - βX).
**Z-Score** : Standardized spread: (spread - mean) / std. Used for mean-reversion signals.
**Correlation** : Strength of linear relationship between paired prices.
**ADF p-value** : Augmented Dickey-Fuller test p-value to test spread stationarity.


## Design Principles
Loosely Coupled Modules: Each step (ingestion, resample, analytics, UI) can run independently.

Extensible: New analytics or indicators can be added in compute_analytics.py without modifying other scripts.

Scalable: Can easily adapt to more symbols or timeframes.

Transparent: Uses standard, readable Python and SQLite—no proprietary services.

Realtime UX: Dashboard updates dynamically every few seconds based on timeframe.

## Folder Structure
binance-analytics-app/
│
├── backend/
│   ├── ingest_ws.py
│   ├── resample_ticks.py
│   ├── compute_analytics.py
│   └── run_pipeline.py
│
├── frontend/
│   └── app.py
│
├── data/
│   └── ticks.db
│
├── README.md
└── architecture.drawio

### Example Output
✅ Saved analytics for BTCUSDT-ETHUSDT @ 2025-11-02T14:20:01+0000 (1m)
   β=1.0213, corr=0.9451, spread=15.92, z=-1.24, adf_p=0.0345


#### Dashboard:

Live Z-score & spread charts.

Alerts when |z| > user threshold.

Download CSV option.