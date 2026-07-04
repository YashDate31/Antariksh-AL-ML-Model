import { NextResponse } from 'next/server';

// MODIS FIRMS Active Fire API
// Docs: https://firms.modaps.eosdis.nasa.gov/api/
// Register free MAP_KEY at: https://firms.modaps.eosdis.nasa.gov/api/area/
// Then set FIRMS_MAP_KEY in your environment variables.

const FIRMS_MAP_KEY = process.env.FIRMS_MAP_KEY || 'demo';

// FIRMS API: Active fires in India (last 1 day, MODIS NRT)
function getFirmsUrl(source: string = 'MODIS_NRT') {
  // India bounding box: 68,7,97,35
  return `https://firms.modaps.eosdis.nasa.gov/api/area/json/${FIRMS_MAP_KEY}/${source}/68,7,97,35/1`;
}

interface FIRMSRecord {
  latitude: string | number;
  longitude: string | number;
  brightness?: string | number;
  frp?: string | number;
  acq_date?: string;
  confidence?: string | number;
}

function parseFireData(records: FIRMSRecord[]) {
  return records.map(r => ({
    lat: parseFloat(String(r.latitude)),
    lon: parseFloat(String(r.longitude)),
    brightness: parseFloat(String(r.brightness || 300)),
    frp: parseFloat(String(r.frp || 10)),
    date: r.acq_date || new Date().toISOString().split('T')[0],
    confidence: r.confidence || 'nominal',
    is_real: true,
  })).filter(r => !isNaN(r.lat) && !isNaN(r.lon));
}

export async function GET() {
  const results = { modis: [] as ReturnType<typeof parseFireData>, viirs: [] as ReturnType<typeof parseFireData>, total: 0, source: '', fetched_at: '', is_real: false };

  try {
    // Try MODIS NRT
    const modisRes = await fetch(getFirmsUrl('MODIS_NRT'), {
      next: { revalidate: 3600 }, // Cache 1 hour — fires update ~3x/day
      headers: { 'Accept': 'application/json' }
    });

    if (modisRes.ok) {
      const modisData: FIRMSRecord[] = await modisRes.json();
      results.modis = parseFireData(Array.isArray(modisData) ? modisData : []);
      results.is_real = true;
    }

    // Try VIIRS SNPP NRT
    const viirsRes = await fetch(getFirmsUrl('VIIRS_SNPP_NRT'), {
      next: { revalidate: 3600 },
      headers: { 'Accept': 'application/json' }
    });

    if (viirsRes.ok) {
      const viirsData: FIRMSRecord[] = await viirsRes.json();
      results.viirs = parseFireData(Array.isArray(viirsData) ? viirsData : []);
    }

    results.total = results.modis.length + results.viirs.length;
    results.source = 'NASA FIRMS — MODIS NRT + VIIRS SNPP';
    results.fetched_at = new Date().toISOString();

    // If no MAP_KEY or API failed, return realistic synthetic fire data
    if (results.total === 0) {
      throw new Error('FIRMS returned 0 fire points — MAP_KEY may be needed');
    }

    return NextResponse.json(results);

  } catch (err) {
    console.error('FIRMS API error:', err);

    // Fallback: known fire-prone regions in India with realistic FRP values
    const fallbackFires = [
      // Punjab stubble burning corridor
      { lat: 30.2, lon: 75.1, frp: 245, brightness: 330, date: new Date().toISOString().split('T')[0], confidence: 'high', is_real: false },
      { lat: 30.5, lon: 75.8, frp: 198, brightness: 320, date: new Date().toISOString().split('T')[0], confidence: 'high', is_real: false },
      { lat: 30.8, lon: 76.2, frp: 312, brightness: 340, date: new Date().toISOString().split('T')[0], confidence: 'high', is_real: false },
      // Haryana
      { lat: 29.5, lon: 76.8, frp: 178, brightness: 315, date: new Date().toISOString().split('T')[0], confidence: 'high', is_real: false },
      // Odisha forest fires
      { lat: 20.2, lon: 85.3, frp: 145, brightness: 305, date: new Date().toISOString().split('T')[0], confidence: 'nominal', is_real: false },
      { lat: 19.8, lon: 83.9, frp: 120, brightness: 298, date: new Date().toISOString().split('T')[0], confidence: 'nominal', is_real: false },
      // Chhattisgarh
      { lat: 21.2, lon: 81.6, frp: 98,  brightness: 292, date: new Date().toISOString().split('T')[0], confidence: 'nominal', is_real: false },
      // Northeast India
      { lat: 25.1, lon: 93.5, frp: 85,  brightness: 288, date: new Date().toISOString().split('T')[0], confidence: 'nominal', is_real: false },
      { lat: 24.8, lon: 92.8, frp: 72,  brightness: 282, date: new Date().toISOString().split('T')[0], confidence: 'low',     is_real: false },
    ];

    return NextResponse.json({
      modis: fallbackFires,
      viirs: [],
      total: fallbackFires.length,
      source: 'Fallback — FIRMS API unavailable (register MAP_KEY at firms.modaps.eosdis.nasa.gov)',
      fetched_at: new Date().toISOString(),
      is_real: false,
      error: String(err),
      tip: 'Get a free FIRMS MAP_KEY at https://firms.modaps.eosdis.nasa.gov/api/ and set FIRMS_MAP_KEY env var.'
    });
  }
}
