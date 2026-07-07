# Travel Request Analytics Dashboard

Interactive Streamlit dashboard for corporate travel-request data exported from SharePoint / Power Automate.

## Prerequisites

- Python 3.10+
- The Excel export file: **`Travel Request List (1).xlsx`**

## Quick Start

```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Place the Excel file
#    Option A — root folder (already works if you cloned the repo as-is):
#      Travel Request List (1).xlsx
#    Option B — dedicated data folder (preferred):
mkdir data
# then copy/move the xlsx into data/

# 4. Run the dashboard
streamlit run app.py
```

The browser will open at **http://localhost:8501** automatically.

## Project Structure

```
.
├── app.py              # Streamlit entry point — layout, tabs, KPIs
├── data_loader.py      # Excel ingest, cleaning, feature engineering
├── charts.py           # All Plotly chart functions
├── kpis.py             # Scalar KPI computations
├── theme.py            # Colour palette, Plotly template, formatters
├── requirements.txt
├── .streamlit/
│   └── config.toml     # Theme + runOnSave
└── data/
    └── Travel_Request_List__1_.xlsx   ← place your export here
```

## Features

| Tab | Content |
|-----|---------|
| **Overview** | Submissions over time, status donut, spend by dept, travel-mode split |
| **Expense Analysis** | Stacked components, box plots, top-10 costliest, integrity check |
| **Routes & Travel** | Trips by destination/origin, trip-length histogram, baggage allowance |
| **Approvals** | Per-approver breakdown, turnaround histogram, pending-requests table |
| **Data Explorer** | Filterable full table with column picker + CSV download |

## Uploading a Fresh Export

Use the **"Upload newer Excel export"** widget in the sidebar to load a new
`.xlsx` file at runtime — no restart required. The app re-caches automatically.

## Data File Notes

- Single sheet named exactly: `Travel Request List (1)`
- Currency: **Philippine Peso (₱ / PHP)**
- ~21 rows, 29 columns (see `data_loader.py` for full schema and parsing rules)
- `Employee code` is mostly null — retained but not relied on

## Extending the Dashboard

- **Geocoded map**: geocode the `destination` column via a free API
  (e.g. `geopy` + Nominatim) and render with `plotly.express.scatter_mapbox`.
- **Additional KPIs**: add pure functions to `kpis.py` and surface them in
  the KPI row inside `app.py`.
- **New charts**: add a function returning a `go.Figure` to `charts.py`, then
  call it from the appropriate tab renderer in `app.py`.
