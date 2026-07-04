import ee
import pandas as pd
from datetime import datetime, timedelta
import os
import time

# ==========================================
# 1. INITIALIZE EARTH ENGINE
# ==========================================
# This requires you to have run `earthengine authenticate` in your terminal first.
try:
    ee.Initialize()
    print("Earth Engine Initialized Successfully!")
except Exception as e:
    print("Failed to initialize Earth Engine. Please run 'earthengine authenticate' in your terminal.")
    print(e)
    exit()

# ==========================================
# 2. CONFIGURATION
# ==========================================
# Define the coordinates for the major cities to match the CPCB data you have
CITIES = {
    'Delhi': ee.Geometry.Point([77.2090, 28.6139]),
    'Mumbai': ee.Geometry.Point([72.8777, 19.0760]),
    'Bengaluru': ee.Geometry.Point([77.5946, 12.9716]),
    'Kolkata': ee.Geometry.Point([88.3639, 22.5726]),
    'Chennai': ee.Geometry.Point([80.2707, 13.0827]),
    'Hyderabad': ee.Geometry.Point([78.4867, 17.3850]),
    'Ahmedabad': ee.Geometry.Point([72.5714, 23.0225]),
    'Lucknow': ee.Geometry.Point([80.9462, 26.8467]),
    'Jaipur': ee.Geometry.Point([75.7873, 26.9124]),
    'Chandigarh': ee.Geometry.Point([76.7794, 30.7333]),
    'Bhopal': ee.Geometry.Point([77.4126, 23.2599])
}

# Date range to match your 2023-2024 CPCB ground data
START_DATE = '2023-01-01'
END_DATE = '2024-12-31'

# Output directory
OUTPUT_DIR = 'data/satellite'
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ==========================================
# 3. EXTRACTION FUNCTIONS
# ==========================================
def extract_gee_data(city_name, point):
    print(f"\nExtracting Data for {city_name}...")
    
    # --- A. SENTINEL-5P (TROPOMI) Pollutants ---
    # NO2
    no2_collection = ee.ImageCollection('COPERNICUS/S5P/NRTI/L3_NO2') \
        .select('NO2_column_number_density') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)
        
    # SO2
    so2_collection = ee.ImageCollection('COPERNICUS/S5P/NRTI/L3_SO2') \
        .select('SO2_column_number_density') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)
        
    # HCHO (Formaldehyde)
    hcho_collection = ee.ImageCollection('COPERNICUS/S5P/NRTI/L3_HCHO') \
        .select('tropospheric_HCHO_column_number_density') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)

    # CO
    co_collection = ee.ImageCollection('COPERNICUS/S5P/NRTI/L3_CO') \
        .select('CO_column_number_density') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)

    # --- B. MODIS (Aerosol & Fire) ---
    # Aerosol Optical Depth (Proxy for PM2.5)
    aod_collection = ee.ImageCollection('MODIS/061/MCD19A2_GRANULES') \
        .select('Optical_Depth_047') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)
        
    # Fire Radiative Power (Active Fires)
    fire_collection = ee.ImageCollection('MODIS/061/MOD14A1') \
        .select('MaxFRP') \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)


    # --- C. ERA5 WEATHER DATA ---
    weather_collection = ee.ImageCollection('ECMWF/ERA5/DAILY') \
        .select(['mean_2m_air_temperature', 'total_precipitation', 'u_component_of_wind_10m', 'v_component_of_wind_10m']) \
        .filterBounds(point) \
        .filterDate(START_DATE, END_DATE)


    # Helper function to convert collection to Pandas DataFrame
    def collection_to_df(collection, band_name, scale=10000):
        def get_value(image):
            # Reduce region to get the mean value over the point (buffered by 10km)
            val = image.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=point.buffer(10000), # 10km radius around city center
                scale=scale,
                maxPixels=1e9
            ).get(band_name)
            
            # Return feature with value and timestamp
            return ee.Feature(None, {
                'value': val,
                'date': image.date().format('YYYY-MM-dd')
            })
            
        features = collection.map(get_value).getInfo()['features']
        df = pd.DataFrame([f['properties'] for f in features])
        if not df.empty:
            df['date'] = pd.to_datetime(df['date'])
            # Average duplicates (some satellites pass twice a day)
            df = df.groupby('date').mean().reset_index()
            df = df.rename(columns={'value': band_name})
        return df

    print("  Fetching NO2...")
    df_no2 = collection_to_df(no2_collection, 'NO2_column_number_density')
    print("  Fetching SO2...")
    df_so2 = collection_to_df(so2_collection, 'SO2_column_number_density')
    print("  Fetching CO...")
    df_co  = collection_to_df(co_collection, 'CO_column_number_density')
    print("  Fetching HCHO...")
    df_hcho = collection_to_df(hcho_collection, 'tropospheric_HCHO_column_number_density')
    print("  Fetching AOD...")
    df_aod = collection_to_df(aod_collection, 'Optical_Depth_047', scale=1000)
    print("  Fetching Fire Radiative Power...")
    df_fire = collection_to_df(fire_collection, 'MaxFRP', scale=1000)
    print("  Fetching Weather Data...")
    df_temp = collection_to_df(weather_collection, 'mean_2m_air_temperature', scale=25000)
    df_precip = collection_to_df(weather_collection, 'total_precipitation', scale=25000)
    df_u_wind = collection_to_df(weather_collection, 'u_component_of_wind_10m', scale=25000)
    df_v_wind = collection_to_df(weather_collection, 'v_component_of_wind_10m', scale=25000)

    # Merge all DataFrames on 'date'
    dfs = [df_no2, df_so2, df_co, df_hcho, df_aod, df_fire, df_temp, df_precip, df_u_wind, df_v_wind]
    
    # Initialize master df with a complete date range
    master_df = pd.DataFrame({'date': pd.date_range(start=START_DATE, end=END_DATE)})
    
    for df in dfs:
        if not df.empty:
            master_df = pd.merge(master_df, df, on='date', how='left')

    # Add City Name
    master_df['City'] = city_name
    
    # Feature Engineering (Wind Speed from U and V vectors)
    if 'u_component_of_wind_10m' in master_df.columns and 'v_component_of_wind_10m' in master_df.columns:
        master_df['Wind_Speed'] = (master_df['u_component_of_wind_10m']**2 + master_df['v_component_of_wind_10m']**2)**0.5
        master_df = master_df.drop(columns=['u_component_of_wind_10m', 'v_component_of_wind_10m'])

    # Save to CSV
    output_path = os.path.join(OUTPUT_DIR, f"{city_name}_gee_data.csv")
    master_df.to_csv(output_path, index=False)
    print(f"  Saved {city_name} data to {output_path}")

# ==========================================
# 4. EXECUTE EXTRACTION
# ==========================================
if __name__ == "__main__":
    print(f"Starting GEE Extraction for {len(CITIES)} cities from {START_DATE} to {END_DATE}")
    for city, point in CITIES.items():
        try:
            extract_gee_data(city, point)
            # Small delay to prevent API rate limiting
            time.sleep(2)
        except Exception as e:
            print(f"Error extracting data for {city}: {e}")
    
    print("\nExtraction Complete! Data saved in data/satellite/")
