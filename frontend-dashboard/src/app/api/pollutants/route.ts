import { NextResponse } from 'next/server';
import { readFileSync } from 'fs';
import { join } from 'path';

// Reads the real stats extracted from GeoTIFF by extract_stats.py
// and feature_importance.json from the XGBoost model

export async function GET() {
  const publicDir = join(process.cwd(), 'public');
  
  const result: Record<string, unknown> = {
    fetched_at: new Date().toISOString(),
  };

  // 1. Read real pollutant stats from GeoTIFF extraction
  try {
    const statsPath = join(publicDir, 'realtime_stats.json');
    const statsRaw  = readFileSync(statsPath, 'utf-8');
    const stats     = JSON.parse(statsRaw);
    result.pollutants    = stats.pollutants;
    result.aqi_stats     = stats.aqi_prediction;
    result.hcho_hotspots = stats.hcho_hotspots;
    result.data_quality  = stats.data_quality;
    result.generated_at  = stats.generated_at;
    result.source        = stats.source;
    result.is_real       = stats.data_quality === 'real';
  } catch {
    result.pollutants = {
      NO2:    { mean: 18.4, display: '18.4 µmol/m²', unit: 'µmol/m²' },
      SO2:    { mean: 7.2,  display: '7.2 µmol/m²',  unit: 'µmol/m²' },
      HCHO:   { mean: 0.024,display: '0.024 mol/m²', unit: 'mol/m²'  },
      Temp_K: { mean: 28.5, display: '28.5 °C',       unit: '°C'      },
      Wind_U: { mean: 2.8,  display: '2.8 m/s',       unit: 'm/s'     },
    };
    result.data_quality = 'placeholder';
    result.is_real = false;
    result.tip = 'Run: python backend/visualization/extract_stats.py to generate real data';
  }

  // 2. Read AQI bounds from web overlay conversion
  try {
    const boundsPath = join(publicDir, 'aqi_bounds.json');
    const boundsRaw  = readFileSync(boundsPath, 'utf-8');
    const bounds     = JSON.parse(boundsRaw);
    result.aqi_bounds = bounds;
    if (!result.aqi_stats) result.aqi_stats = bounds.aqi_stats;
  } catch {
    result.aqi_bounds = null;
  }

  // 3. Read XGBoost model feature importance
  try {
    const importancePath = join(publicDir, 'feature_importance.json');
    const importanceRaw  = readFileSync(importancePath, 'utf-8');
    const importance     = JSON.parse(importanceRaw);
    result.model_metrics = {
      mae:     importance.mae,
      r2:      importance.r2,
      features: importance.features,
      model:   'XGBoost Regressor v2',
      is_real: true,
    };
  } catch {
    result.model_metrics = null;
  }

  return NextResponse.json(result);
}
