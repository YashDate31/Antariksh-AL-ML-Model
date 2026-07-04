import { NextResponse } from 'next/server';

// OpenAQ API v3 — Free, no auth needed
// Docs: https://docs.openaq.org/
// Provides real PM2.5 sensor readings for India cities

const OPENAQ_BASE = 'https://api.openaq.org/v3';

const CITY_COORDS: Record<string, [number, number]> = {
  'Delhi':      [77.10, 28.70],
  'Mumbai':     [72.88, 19.08],
  'Kolkata':    [88.36, 22.57],
  'Chennai':    [80.27, 13.08],
  'Bengaluru':  [77.59, 12.97],
  'Hyderabad':  [78.48, 17.38],
  'Lucknow':    [80.95, 26.85],
  'Pune':       [73.86, 18.52],
  'Ahmedabad':  [72.57, 23.02],
  'Patna':      [85.14, 25.59],
  'Bhopal':     [77.41, 23.26],
  'Jaipur':     [75.79, 26.91],
  'Kanpur':     [80.35, 26.44],
  'Varanasi':   [82.97, 25.32],
};

// PM2.5 µg/m³ → AQI (US EPA standard breakpoints)
function pm25ToAQI(pm: number): number {
  const breakpoints = [
    [0,    12,   0,   50],
    [12.1, 35.4, 51,  100],
    [35.5, 55.4, 101, 150],
    [55.5, 150.4,151, 200],
    [150.5,250.4,201, 300],
    [250.5,350.4,301, 400],
    [350.5,500,  401, 500],
  ];
  for (const [clo, chi, ilo, ihi] of breakpoints) {
    if (pm >= clo && pm <= chi) {
      return Math.round(((ihi - ilo) / (chi - clo)) * (pm - clo) + ilo);
    }
  }
  return pm > 500 ? 500 : 0;
}

function getAQICategory(aqi: number) {
  if (aqi <= 50)  return { label: 'Good',           color: '#00e400' };
  if (aqi <= 100) return { label: 'Moderate',        color: '#ffff00' };
  if (aqi <= 150) return { label: 'Sensitive',       color: '#ff7e00' };
  if (aqi <= 200) return { label: 'Unhealthy',       color: '#ff0000' };
  if (aqi <= 300) return { label: 'Very Unhealthy',  color: '#8f3f97' };
  return           { label: 'Hazardous',             color: '#7e0023' };
}

interface OpenAQLocation {
  name: string;
  locality?: string;
  country?: { name: string };
  coordinates?: { latitude: number; longitude: number };
  sensors?: { parameter?: { name: string }; lastValue?: number; lastUpdated?: string }[];
}

export async function GET() {
  try {
    // Fetch Indian station locations with latest PM2.5 readings
    const url = `${OPENAQ_BASE}/locations?countries_id=100&parameters_id=2&limit=100&order_by=lastUpdated&sort_order=desc`;
    const res = await fetch(url, {
      next: { revalidate: 1800 }, // Cache 30 min
      headers: { 'Accept': 'application/json', 'X-API-Key': '' }
    });

    if (!res.ok) throw new Error(`OpenAQ returned ${res.status}`);

    const json = await res.json();
    const results: OpenAQLocation[] = json.results ?? [];

    // Group by city/locality, pick best PM2.5 reading per city
    const cityMap: Record<string, { values: number[]; state: string; lat?: number; lon?: number }> = {};

    for (const loc of results) {
      const city = (loc.locality ?? loc.name ?? '').split(' ')[0];
      if (!city) continue;

      for (const sensor of (loc.sensors ?? [])) {
        if (sensor.parameter?.name?.toLowerCase().includes('pm25') && 
            sensor.lastValue && sensor.lastValue > 0) {
          if (!cityMap[city]) cityMap[city] = {
            values: [], state: loc.country?.name ?? 'India',
            lat: loc.coordinates?.latitude,
            lon: loc.coordinates?.longitude
          };
          cityMap[city].values.push(sensor.lastValue);
        }
      }
    }

    const cities = Object.entries(cityMap)
      .filter(([, d]) => d.values.length > 0)
      .map(([city, data]) => {
        const pm25avg = data.values.reduce((a, b) => a + b, 0) / data.values.length;
        const aqi = pm25ToAQI(pm25avg);
        const cat = getAQICategory(aqi);
        const knownCoords = CITY_COORDS[city];
        return {
          city,
          state: data.state,
          aqi,
          pm25: Math.round(pm25avg * 10) / 10,
          category: cat.label,
          color: cat.color,
          coords: knownCoords ?? (data.lat && data.lon ? [data.lon, data.lat] as [number,number] : null),
          source: 'OpenAQ (live PM2.5 sensor)',
          is_real: true,
        };
      })
      .sort((a, b) => b.aqi - a.aqi)
      .slice(0, 14);

    if (cities.length === 0) throw new Error('No valid PM2.5 readings from OpenAQ');

    return NextResponse.json({
      cities,
      count: cities.length,
      fetched_at: new Date().toISOString(),
      source: 'OpenAQ v3 — Real-time PM2.5 sensors across India',
      is_real: true,
    });

  } catch (err) {
    console.error('AQI API error:', err);

    // Reliable fallback with clear labeling
    return NextResponse.json({
      cities: [
        { city: 'Delhi',     state: 'Delhi',         aqi: 189, category: 'Unhealthy',    color: '#ff0000', coords: [77.10, 28.70], is_real: false, pm25: 95.2 },
        { city: 'Lucknow',   state: 'Uttar Pradesh', aqi: 175, category: 'Unhealthy',    color: '#ff0000', coords: [80.95, 26.85], is_real: false, pm25: 82.1 },
        { city: 'Kolkata',   state: 'West Bengal',   aqi: 164, category: 'Unhealthy',    color: '#ff0000', coords: [88.36, 22.57], is_real: false, pm25: 72.4 },
        { city: 'Patna',     state: 'Bihar',         aqi: 158, category: 'Unhealthy',    color: '#ff0000', coords: [85.14, 25.59], is_real: false, pm25: 66.8 },
        { city: 'Ahmedabad', state: 'Gujarat',       aqi: 121, category: 'Sensitive',    color: '#ff7e00', coords: [72.57, 23.02], is_real: false, pm25: 42.5 },
        { city: 'Mumbai',    state: 'Maharashtra',   aqi: 112, category: 'Sensitive',    color: '#ff7e00', coords: [72.88, 19.08], is_real: false, pm25: 38.1 },
        { city: 'Hyderabad', state: 'Telangana',     aqi: 98,  category: 'Moderate',     color: '#ffff00', coords: [78.48, 17.38], is_real: false, pm25: 31.2 },
        { city: 'Pune',      state: 'Maharashtra',   aqi: 88,  category: 'Moderate',     color: '#ffff00', coords: [73.86, 18.52], is_real: false, pm25: 26.4 },
        { city: 'Bengaluru', state: 'Karnataka',     aqi: 82,  category: 'Moderate',     color: '#ffff00', coords: [77.59, 12.97], is_real: false, pm25: 23.9 },
        { city: 'Chennai',   state: 'Tamil Nadu',    aqi: 76,  category: 'Moderate',     color: '#ffff00', coords: [80.27, 13.08], is_real: false, pm25: 21.4 },
      ],
      count: 10,
      fetched_at: new Date().toISOString(),
      source: 'Fallback — OpenAQ API unavailable',
      is_real: false,
      error: String(err),
    });
  }
}
