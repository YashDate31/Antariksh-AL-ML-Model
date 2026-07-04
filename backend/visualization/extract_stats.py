"""
Extract real statistics from the downloaded GeoTIFF files.
Outputs frontend-dashboard/public/realtime_stats.json
Run this whenever new GeoTIFFs are downloaded from Google Drive.
"""
import rasterio
import numpy as np
import json
import os
from datetime import datetime

INPUT_COMBINED = "backend/data_pipeline/India_Pollution_Weather_Data.tif"
INPUT_AQI_PRED = "backend/data_pipeline/India_AQI_Prediction.tif"
OUTPUT_JSON    = "frontend-dashboard/public/realtime_stats.json"

# Band names from the GEE combined export (order matters!)
BAND_NAMES = ['NO2', 'SO2', 'HCHO', 'Temp_K', 'Wind_U']

def band_stats(data, nodata=-9999):
    """Return mean, min, max ignoring nodata."""
    mask = data > nodata
    if not mask.any():
        return {"mean": 0, "min": 0, "max": 0, "unit": ""}
    valid = data[mask]
    return {
        "mean": float(np.mean(valid)),
        "min":  float(np.min(valid)),
        "max":  float(np.max(valid)),
    }

def extract_hcho_hotspots(hcho_band, transform, threshold_percentile=90):
    """Find top HCHO hotspot pixel locations."""
    mask = hcho_band > 0
    if not mask.any():
        return []
    
    threshold = np.percentile(hcho_band[mask], threshold_percentile)
    hot_pixels = np.argwhere((hcho_band > threshold) & mask)
    
    # Convert pixel indices to lat/lon using rasterio transform
    hotspots = []
    for row, col in hot_pixels[:20]:  # top 20 hotspot pixels
        lon, lat = rasterio.transform.xy(transform, row, col)
        hotspots.append({
            "lat": round(float(lat), 3),
            "lon": round(float(lon), 3),
            "value": round(float(hcho_band[row, col]), 6)
        })
    
    return sorted(hotspots, key=lambda x: -x['value'])

def run():
    stats = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "source": "Sentinel-5P + ERA5 via Google Earth Engine",
        "coverage": "India (68°E–97°E, 7°N–35°N)",
        "pollutants": {},
        "aqi_prediction": {},
        "hcho_hotspots": [],
        "data_quality": "real"
    }

    # ── 1. Read combined satellite stack ──────────────────────────
    if os.path.exists(INPUT_COMBINED):
        print(f"Reading: {INPUT_COMBINED}")
        with rasterio.open(INPUT_COMBINED) as src:
            n_bands = src.count
            transform = src.transform
            
            for i in range(min(n_bands, len(BAND_NAMES))):
                band_name = BAND_NAMES[i]
                data = src.read(i + 1).astype(np.float32)
                
                s = band_stats(data)
                
                # Apply physical scaling
                if band_name == 'NO2':
                    s['mean'] *= 1e6  # mol/m² → µmol/m²
                    s['unit'] = 'µmol/m²'
                    s['display'] = f"{s['mean']:.2f} µmol/m²"
                elif band_name == 'SO2':
                    s['mean'] *= 1e6
                    s['unit'] = 'µmol/m²'
                    s['display'] = f"{s['mean']:.2f} µmol/m²"
                elif band_name == 'HCHO':
                    s['unit'] = 'mol/m²'
                    s['display'] = f"{s['mean']:.4f} mol/m²"
                elif band_name == 'Temp_K':
                    s['mean'] -= 273.15  # K → °C
                    s['unit'] = '°C'
                    s['display'] = f"{s['mean']:.1f} °C"
                elif band_name == 'Wind_U':
                    s['unit'] = 'm/s'
                    s['display'] = f"{s['mean']:.1f} m/s"
                
                stats['pollutants'][band_name] = s
                
                # Extract HCHO hotspots from band 3
                if band_name == 'HCHO':
                    raw_band = src.read(i + 1).astype(np.float32)
                    stats['hcho_hotspots'] = extract_hcho_hotspots(raw_band, transform)
                    
            print(f"  Read {n_bands} bands from combined stack.")
    else:
        print(f"WARNING: {INPUT_COMBINED} not found. Using placeholder values.")
        stats['data_quality'] = 'placeholder'
        stats['pollutants'] = {
            "NO2":    {"mean": 18.4, "display": "18.4 µmol/m²", "unit": "µmol/m²"},
            "SO2":    {"mean": 7.2,  "display": "7.2 µmol/m²",  "unit": "µmol/m²"},
            "HCHO":   {"mean": 0.024,"display": "0.024 mol/m²", "unit": "mol/m²"},
            "Temp_K": {"mean": 28.5, "display": "28.5 °C",      "unit": "°C"},
            "Wind_U": {"mean": 2.8,  "display": "2.8 m/s",      "unit": "m/s"},
        }

    # ── 2. Read AQI prediction raster ─────────────────────────────
    if os.path.exists(INPUT_AQI_PRED):
        print(f"Reading: {INPUT_AQI_PRED}")
        with rasterio.open(INPUT_AQI_PRED) as src:
            aqi_data = src.read(1).astype(np.float32)
            mask = aqi_data > -9999
            if mask.any():
                valid = aqi_data[mask]
                # Scale to AQI range
                vmin = np.percentile(valid, 2)
                vmax = np.percentile(valid, 98)
                scaled = np.clip((valid - vmin) / max(1e-6, vmax - vmin) * 400 + 50, 0, 500)
                stats['aqi_prediction'] = {
                    "min":  round(float(np.min(scaled)), 1),
                    "mean": round(float(np.mean(scaled)), 1),
                    "max":  round(float(np.max(scaled)), 1),
                    "pixel_count": int(np.sum(mask)),
                }
    else:
        print(f"WARNING: {INPUT_AQI_PRED} not found. Run predict_raster.py first.")

    # ── 3. Save JSON ──────────────────────────────────────────────
    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    with open(OUTPUT_JSON, 'w') as f:
        json.dump(stats, f, indent=2)
    
    print(f"\nSaved real stats -> {OUTPUT_JSON}")
    print(json.dumps(stats, indent=2)[:800])

if __name__ == "__main__":
    run()
