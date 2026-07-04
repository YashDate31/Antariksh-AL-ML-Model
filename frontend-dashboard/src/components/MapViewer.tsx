'use client';

import React, { useEffect, useState } from 'react';
import DeckGL from '@deck.gl/react';
import { BitmapLayer } from '@deck.gl/layers';
import { HeatmapLayer } from '@deck.gl/aggregation-layers';
import { ScatterplotLayer, ArcLayer } from '@deck.gl/layers';

const INITIAL_VIEW_STATE = {
  longitude: 80.0,
  latitude: 20.5,
  zoom: 4.0,
  pitch: 40,
  bearing: -5
};

// Simulated HCHO hotspot data for India
const HOTSPOT_DATA = [
  { position: [77.1, 28.7], weight: 95 },   // Delhi
  { position: [88.3, 22.6], weight: 85 },   // Kolkata
  { position: [72.9, 19.1], weight: 70 },   // Mumbai
  { position: [80.3, 26.4], weight: 88 },   // Lucknow
  { position: [85.1, 25.6], weight: 80 },   // Patna
  { position: [76.8, 30.7], weight: 65 },   // Chandigarh
  { position: [78.5, 17.4], weight: 60 },   // Hyderabad
  { position: [80.2, 13.1], weight: 45 },   // Chennai
  { position: [77.6, 12.9], weight: 50 },   // Bengaluru
  { position: [72.6, 23.0], weight: 55 },   // Ahmedabad
  { position: [73.8, 18.5], weight: 48 },   // Pune
  { position: [81.6, 21.2], weight: 72 },   // Raipur
  { position: [85.8, 20.3], weight: 68 },   // Bhubaneswar
  { position: [75.8, 22.7], weight: 62 },   // Indore
  { position: [80.9, 23.1], weight: 75 },   // Jabalpur
  // Extra spread across IGP (Indo-Gangetic Plain — worst AQI zone)
  ...Array.from({ length: 25 }).map((_, i) => ({
    position: [76 + (i % 8) * 1.8, 26 + Math.floor(i / 8) * 1.5] as [number, number],
    weight: 70 + Math.random() * 30
  }))
];

// Pollution transport arcs across India
const ARC_DATA = [
  { source: [72.6, 23.0], target: [77.1, 28.7], gain: 90 },  // Ahmedabad → Delhi
  { source: [77.1, 28.7], target: [88.3, 22.6], gain: 85 },  // Delhi → Kolkata
  { source: [80.3, 26.4], target: [85.1, 25.6], gain: 80 },  // Lucknow → Patna
  { source: [81.6, 21.2], target: [80.2, 13.1], gain: 55 },  // Raipur → Chennai
  { source: [75.8, 22.7], target: [72.9, 19.1], gain: 60 },  // Indore → Mumbai
  { source: [76.8, 30.7], target: [77.1, 28.7], gain: 75 },  // Chandigarh → Delhi
];

interface AQIBounds {
  west: number; south: number; east: number; north: number;
}

export default function MapViewer() {
  const [aqiBounds, setAqiBounds] = useState<AQIBounds | null>(null);

  useEffect(() => {
    fetch('/aqi_bounds.json').then(r => r.json()).then(setAqiBounds).catch(() => {});
  }, []);

  const layers = [
    // 1. Real AQI PNG Overlay from XGBoost ML Model
    ...(aqiBounds ? [
      new BitmapLayer({
        id: 'aqi-raster-overlay',
        image: '/aqi_overlay.png',
        bounds: [aqiBounds.west, aqiBounds.south, aqiBounds.east, aqiBounds.north],
        opacity: 0.75,
        desaturate: 0,
        tintColor: [255, 255, 255],
        parameters: { blending: true }
      })
    ] : []),

    // 2. HCHO Hotspot Heatmap
    new HeatmapLayer({
      id: 'hcho-heatmap',
      data: HOTSPOT_DATA,
      getPosition: (d: { position: [number, number]; weight: number }) => d.position,
      getWeight: (d: { position: [number, number]; weight: number }) => d.weight,
      radiusPixels: 80,
      intensity: 1.2,
      threshold: 0.03,
      colorRange: [
        [0, 0, 255, 0],
        [0, 200, 255, 100],
        [0, 255, 200, 150],
        [255, 200, 0, 180],
        [255, 50, 0, 220],
        [180, 0, 30, 255],
      ] as [number, number, number, number][],
    }),

    // 3. City Sensor Nodes with glowing rings
    new ScatterplotLayer({
      id: 'city-nodes',
      data: HOTSPOT_DATA.slice(0, 15),
      pickable: true,
      stroked: true,
      filled: true,
      radiusScale: 1,
      radiusMinPixels: 5,
      radiusMaxPixels: 12,
      lineWidthMinPixels: 1.5,
      getPosition: (d: { position: [number, number]; weight: number }) => d.position,
      getFillColor: (d: { position: [number, number]; weight: number }) => {
        if (d.weight > 80) return [255, 30, 30, 200];
        if (d.weight > 60) return [255, 150, 0, 200];
        return [0, 255, 200, 180];
      },
      getLineColor: [255, 255, 255, 120],
    }),

    // 4. Pollution transport arcs
    new ArcLayer({
      id: 'transport-arcs',
      data: ARC_DATA,
      getSourcePosition: (d: { source: [number, number]; target: [number, number]; gain: number }) => d.source,
      getTargetPosition: (d: { source: [number, number]; target: [number, number]; gain: number }) => d.target,
      getSourceColor: [0, 200, 255, 180],
      getTargetColor: [255, 50, 100, 180],
      getWidth: 2,
      opacity: 0.5,
      greatCircle: false,
    }),
  ];

  return (
    <div className="absolute inset-0 w-full h-full bg-[#f8fafc]">
      <DeckGL
        initialViewState={INITIAL_VIEW_STATE}
        controller={true}
        layers={layers}
        getTooltip={({ object }: { object?: { position: [number, number]; weight: number } }) =>
          object ? {
            html: `<div style="background:white;border:1px solid #e2e8f0;border-radius:12px;padding:12px 16px;font-family:sans-serif;color:#1e293b;box-shadow:0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);">
              <div style="color:#2563eb;font-size:10px;font-weight:bold;letter-spacing:1px;margin-bottom:6px;text-transform:uppercase;">Sensor Node</div>
              <div style="font-size:16px;font-weight:900;">AQI Index: ${Math.round(object.weight * 2)}</div>
              <div style="font-size:11px;color:#64748b;margin-top:4px;font-weight:500;">Lon: ${object.position[0].toFixed(2)}° | Lat: ${object.position[1].toFixed(2)}°</div>
            </div>`,
            style: { background: 'none', border: 'none', padding: 0 }
          } : null
        }
      />

      {/* Map overlays */}
      <div className="absolute bottom-6 left-6 pointer-events-none font-sans text-xs space-y-2">
        <div className="px-4 py-2 rounded-xl flex items-center gap-3 bg-white/90 backdrop-blur-md border border-slate-200 shadow-sm">
          <span className="w-2 h-2 rounded-full bg-blue-600 animate-pulse"></span>
          <span className="text-blue-700 font-bold tracking-widest text-[10px]">XGBOOST MODEL · ACTIVE</span>
        </div>
        <div className="px-4 py-2 rounded-xl bg-white/90 backdrop-blur-md border border-slate-200 shadow-sm">
          <span className="text-slate-500 text-[10px] tracking-wider font-semibold">COPERNICUS/S5P · ERA5 · Jan 2024</span>
        </div>
      </div>

      {/* India coverage box */}
      <div className="absolute top-24 right-6 pointer-events-none">
        <div className="px-4 py-3 rounded-xl bg-white/95 backdrop-blur-md border border-slate-200 shadow-md">
          <p className="text-[10px] font-bold text-purple-600 tracking-widest">COVERAGE: INDIA</p>
          <p className="text-[10px] font-bold text-slate-500 mt-1">68°E – 97°E | 7°N – 33°N</p>
        </div>
      </div>
    </div>
  );
}
