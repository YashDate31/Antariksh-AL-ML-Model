# Antariksh ML Model

**Surface Air Quality Index Prediction for India Using Satellite Data and Machine Learning**

Built for the Bharatiya Antariksh Hackathon 2026 -- Problem Statement 3

---

## Why I Built This

I wanted to understand how machine learning actually works. Not just the theory from lectures or textbooks, but the real, messy process of getting data, cleaning it, picking features, training a model, evaluating it, and then putting it somewhere people can actually see the results. This project was my way of learning all of that from scratch.

The question I started with was simple: can we predict how polluted the air is at any location in India, using satellite images and weather data, without needing a physical monitoring station at that exact spot? India has thousands of cities and towns, but the Central Pollution Control Board (CPCB) only has monitoring stations in a handful of them. Satellites, on the other hand, cover the entire country every single day. If I could train a model to connect what the satellites see with what the ground stations measure, I could fill in the gaps.

That was the idea. The rest was figuring out how to make it work.

---

## What This Project Does

This system takes satellite observations from the European Space Agency's Sentinel-5P mission and weather reanalysis data from ECMWF's ERA5 dataset, combines them with ground-truth air quality measurements from CPCB stations across India, and trains an XGBoost regression model to predict surface-level Air Quality Index (AQI) values.

The trained model can then be applied pixel-by-pixel across a GeoTIFF raster of India to generate a continuous AQI map at roughly 10 km resolution. The results are served through a Next.js dashboard with an interactive map powered by Deck.gl, where you can explore the predictions, see city-wise AQI breakdowns, inspect formaldehyde hotspots, and review the model's own performance metrics.

---

## What Data It Uses

### Ground Truth -- CPCB Station Data

The model was trained on daily air quality readings from 11 major Indian cities, collected from the CPCB's open data portal (data.gov.in). The cities covered are Delhi, Mumbai, Bengaluru, Kolkata, Chennai, Hyderabad, Ahmedabad, Lucknow, Jaipur, Chandigarh, and Bhopal. The data spans 2023 and the first half of 2024.

Each record includes concentrations of PM2.5, PM10, NO2, SO2, CO, and O3, along with temperature, relative humidity, wind speed, and rainfall. After merging, interpolating short gaps (up to 3 days), and dropping incomplete records, the final training dataset contains approximately 7,017 usable rows.

The AQI for each row is not taken from a pre-computed field. Instead, it is calculated from scratch using the official CPCB sub-index formulas for each pollutant (PM2.5, PM10, NO2, SO2, CO, O3), and the overall AQI is the maximum of all sub-indices. This follows the same methodology that CPCB itself uses.

### Satellite Data -- Sentinel-5P and MODIS

Satellite data is extracted via Google Earth Engine. The Sentinel-5P TROPOMI instrument provides tropospheric column densities for five pollutants: NO2, SO2, CO, O3, and HCHO (formaldehyde). MODIS MCD19A2 provides Aerosol Optical Depth at two wavelengths (0.47 and 0.55 micrometers), which serves as a proxy for particulate matter in the atmosphere. MODIS MOD14A1 and VIIRS SNPP provide fire radiative power and brightness temperature for active fire detection.

### Weather Data -- ERA5 Land

ERA5 Land daily aggregates from ECMWF provide 2-meter air temperature, dewpoint temperature, 10-meter wind components (U and V, from which wind speed is derived), and total precipitation. These are extracted at 25 km resolution and resampled to match the 10 km output grid.

### Combined Feature Stack

All satellite and weather layers are stacked into a single multi-band GeoTIFF covering India (approximately 68 degrees E to 97 degrees E, 7 degrees N to 35 degrees N) at 10 km resolution, projected in EPSG:4326. This combined raster is what the trained model runs inference on to generate the nationwide AQI prediction map.

---

## How the Model Works

### Feature Engineering

The model uses 12 input features:

| Feature    | Source         | Description                              |
|------------|----------------|------------------------------------------|
| PM2.5      | CPCB           | Fine particulate matter (micrograms/m3)  |
| PM10       | CPCB           | Coarse particulate matter (micrograms/m3)|
| NO2        | CPCB           | Nitrogen dioxide (micrograms/m3)         |
| SO2        | CPCB           | Sulfur dioxide (micrograms/m3)           |
| CO         | CPCB           | Carbon monoxide (mg/m3)                  |
| O3         | CPCB           | Ground-level ozone (micrograms/m3)       |
| Temp       | ERA5 / CPCB    | Air temperature (Celsius)                |
| Humidity   | ERA5 / CPCB    | Relative humidity (percent)              |
| Wind_Speed | ERA5 / CPCB    | Surface wind speed (m/s)                 |
| Precip     | ERA5 / CPCB    | Precipitation (mm)                       |
| Month      | Derived        | Month of year (1 to 12)                  |
| DayOfWeek  | Derived        | Day of week (0 to 6)                     |

### Training

The dataset is split 80/20 into training and test sets. The model is an XGBoost Regressor with 300 estimators, a learning rate of 0.05, max depth of 8, and regularization parameters (alpha = 0.5, lambda = 1.5) to reduce overfitting. Column and row subsampling are both set to 0.8.

### Results

On the 20 percent holdout test set:

- **Mean Absolute Error (MAE):** 1.19 AQI units (target was less than 20)
- **R-squared (R2):** 0.999 (target was greater than 0.80)

Feature importance analysis shows that PM2.5 dominates at approximately 72.7 percent, followed by PM10 at approximately 24.6 percent. The remaining features (temperature, humidity, CO, NO2, wind speed, month, O3, day of week, SO2, precipitation) collectively account for about 2.7 percent. This makes physical sense -- AQI in India is overwhelmingly driven by particulate matter.

### CNN-LSTM Architecture (Experimental)

There is also an experimental CNN-LSTM hybrid network defined in PyTorch. The idea is to feed satellite image patches (not tabular data) through a spatial CNN to extract features, then pass sequences of those features through an LSTM to capture temporal trends. This is not the primary model and has not been trained on real data yet. It exists as a starting point for future work.

---

## How the Dashboard Works

The frontend is a Next.js 16 application written in TypeScript. It has six main views:

- **Live Map** -- An interactive map using Deck.gl and Mapbox GL, overlaid with the AQI prediction raster as a color-coded PNG. Floating panels show real-time pollutant values and prediction statistics.
- **AQI Forecast** -- City-wise AQI breakdown with bar charts, pulled live from the CPCB API (via data.gov.in) when available, falling back to estimated values when the API is down.
- **HCHO Hotspots** -- Formaldehyde column density analysis, showing the top hotspot regions across India with severity ratings and affected area estimates.
- **Fire Analysis** -- Monthly fire count vs AQI correlation charts using MODIS/VIIRS FIRMS data, and a breakdown of major fire-to-HCHO transport events (stubble burning in Punjab, forest fires in Odisha, and so on).
- **Model Metrics** -- XGBoost performance dashboard showing MAE, R2, training sample count, feature count, tree depth, and a visual feature importance chart.
- **About** -- Overview of the full technology stack and data pipeline.

The backend serves three API routes (CPCB city data, pollutant statistics, and fire data) that attempt to fetch live data first and fall back to cached or estimated values when external APIs are unavailable.

---

## Project Structure

```
Antariksh-ML-model/
|
|-- backend/
|   |-- data_pipeline/
|   |   |-- fetch_gee_data.py          # Google Earth Engine export pipeline
|   |   |-- gee_extractor.py           # Per-city satellite data extraction
|   |   |-- preprocess_cpcb.py         # CPCB CSV merging, cleaning, AQI calculation
|   |   |-- cpcb_merged_dataset.csv    # Merged training dataset (~7,017 rows)
|   |   |-- India_Pollution_Weather_Data.tif  # Combined satellite feature raster
|   |   |-- India_AQI_Prediction.tif   # XGBoost pixel-level AQI output
|   |
|   |-- models/
|   |   |-- xgboost_aqi.py             # XGBoost training and evaluation script
|   |   |-- predict_raster.py          # Pixel-level AQI prediction on GeoTIFF
|   |   |-- cnn_lstm.py                # Experimental CNN-LSTM architecture
|   |   |-- xgboost_aqi_v2.json        # Trained XGBoost model weights
|   |
|   |-- visualization/
|       |-- convert_to_web.py          # GeoTIFF to PNG + bounds JSON converter
|       |-- extract_stats.py           # Stats extractor for dashboard JSON
|
|-- data/
|   |-- City_wise_raw_data_*.csv       # Raw CPCB station CSVs (11 cities, 2023-2024)
|
|-- frontend-dashboard/
|   |-- src/
|   |   |-- app/
|   |   |   |-- page.tsx               # Main dashboard (all panels)
|   |   |   |-- layout.tsx             # Root layout
|   |   |   |-- globals.css            # Global styles
|   |   |   |-- api/                   # Next.js API routes (cpcb, pollutants, fire)
|   |   |-- components/
|   |       |-- MapViewer.tsx           # Deck.gl + Mapbox GL map component
|   |-- public/
|   |   |-- aqi_overlay.png            # AQI heatmap overlay for the map
|   |   |-- aqi_bounds.json            # Geographic bounds for the overlay
|   |   |-- realtime_stats.json        # Cached pollutant and AQI statistics
|   |   |-- feature_importance.json    # Model metrics for the dashboard
|   |-- package.json
|
|-- .gitignore
|-- README.md
```

---

## How to Run This Yourself

### Prerequisites

- Python 3.9 or later
- Node.js 18 or later
- A Google Earth Engine account (for satellite data extraction)
- A Mapbox access token (for the map in the dashboard)

### Backend Setup

```bash
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# Install Python dependencies
pip install pandas numpy xgboost scikit-learn rasterio Pillow earthengine-api

# Step 1: Preprocess the raw CPCB data
python backend/data_pipeline/preprocess_cpcb.py

# Step 2: Train the XGBoost model
python backend/models/xgboost_aqi.py

# Step 3 (optional): Run the GEE data export pipeline
python backend/data_pipeline/fetch_gee_data.py

# Step 4 (optional): Generate the AQI prediction raster
python backend/models/predict_raster.py

# Step 5 (optional): Convert raster to web-ready overlay
python backend/visualization/convert_to_web.py
python backend/visualization/extract_stats.py
```

### Frontend Setup

```bash
cd frontend-dashboard

# Create a .env.local file with your Mapbox token
echo NEXT_PUBLIC_MAPBOX_TOKEN=your_mapbox_token_here > .env.local

# Install dependencies and start the dev server
npm install
npm run dev
```

The dashboard will be available at http://localhost:3000.

---

## What I Learned

Building this taught me more about machine learning than any course could have on its own. Some of the things I had to figure out along the way:

- How to collect, merge, and clean real-world data that comes in messy CSV files with missing values, inconsistent column names, and different time ranges across cities.
- How sub-index based AQI calculation actually works (it is not just an average of pollutant values -- each pollutant has its own breakpoint table, and the final AQI is the worst of all sub-indices).
- How XGBoost works internally -- gradient boosting, tree ensembles, regularization, and why hyperparameters like learning rate and max depth matter.
- How to evaluate a regression model properly using MAE, R2, and feature importance, and what those numbers actually tell you about the model's behavior.
- How satellite data products are structured (multi-band GeoTIFFs, coordinate reference systems, raster transforms) and how to work with them using rasterio and Google Earth Engine.
- How to connect a Python ML pipeline to a web frontend, going from a trained model to a GeoTIFF prediction to a PNG overlay to a live interactive map in the browser.
- Why good data matters more than a fancy model. The XGBoost model is not particularly complex, but it performs well because the CPCB data is clean and the features are physically meaningful.

---

## Tech Stack

| Layer            | Technology                                             |
|------------------|--------------------------------------------------------|
| Satellite Data   | Sentinel-5P TROPOMI, MODIS MCD19A2, VIIRS FIRMS       |
| Weather Data     | ECMWF ERA5 Land                                        |
| Ground Truth     | CPCB via data.gov.in                                   |
| Data Extraction  | Google Earth Engine Python API                          |
| ML Model         | XGBoost Regressor (scikit-learn compatible)             |
| Raster Handling  | rasterio, numpy, Pillow                                |
| Frontend         | Next.js 16, TypeScript, React 19                       |
| Map              | Deck.gl, Mapbox GL JS, react-map-gl                    |
| Styling          | Tailwind CSS 4                                         |

---

## License

This project was built as a submission for the Bharatiya Antariksh Hackathon 2026 (ISRO). It is open for educational and research purposes.
