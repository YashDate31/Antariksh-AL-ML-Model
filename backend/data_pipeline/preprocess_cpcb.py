import os
import pandas as pd
import numpy as np

DATA_DIR = "data"
OUTPUT_FILE = "backend/data_pipeline/cpcb_merged_dataset.csv"

# The columns we want to extract and rename
COLUMNS_MAPPING = {
    'Timestamp': 'Date',
    'PM2.5 (µg/m³)': 'PM2.5',
    'PM10 (µg/m³)': 'PM10',
    'NO2 (µg/m³)': 'NO2',
    'SO2 (µg/m³)': 'SO2',
    'CO (mg/m³)': 'CO',
    'Ozone (µg/m³)': 'O3',
    'AT (°C)': 'Temp',
    'RH (%)': 'Humidity',
    'WS (m/s)': 'Wind_Speed',
    'RF (mm)': 'Precip'
}

# --- CPCB AQI Calculation Functions ---
def get_pm25_subindex(x):
    if x <= 30: return x * 50 / 30
    elif x <= 60: return 50 + (x - 30) * 50 / 30
    elif x <= 90: return 100 + (x - 60) * 100 / 30
    elif x <= 120: return 200 + (x - 90) * 100 / 30
    elif x <= 250: return 300 + (x - 120) * 100 / 130
    elif x > 250: return 400 + (x - 250) * 100 / 130
    else: return 0

def get_pm10_subindex(x):
    if x <= 50: return x
    elif x <= 100: return x
    elif x <= 250: return 100 + (x - 100) * 100 / 150
    elif x <= 350: return 200 + (x - 250) * 100 / 100
    elif x <= 430: return 300 + (x - 350) * 100 / 80
    elif x > 430: return 400 + (x - 430) * 100 / 80
    else: return 0

def get_so2_subindex(x):
    if x <= 40: return x * 50 / 40
    elif x <= 80: return 50 + (x - 40) * 50 / 40
    elif x <= 380: return 100 + (x - 80) * 100 / 300
    elif x <= 800: return 200 + (x - 380) * 100 / 420
    elif x <= 1600: return 300 + (x - 800) * 100 / 800
    elif x > 1600: return 400 + (x - 1600) * 100 / 800
    else: return 0

def get_no2_subindex(x):
    if x <= 40: return x * 50 / 40
    elif x <= 80: return 50 + (x - 40) * 50 / 40
    elif x <= 180: return 100 + (x - 80) * 100 / 100
    elif x <= 280: return 200 + (x - 180) * 100 / 100
    elif x <= 400: return 300 + (x - 280) * 100 / 120
    elif x > 400: return 400 + (x - 400) * 100 / 120
    else: return 0

def get_co_subindex(x):
    if x <= 1: return x * 50 / 1
    elif x <= 2: return 50 + (x - 1) * 50 / 1
    elif x <= 10: return 100 + (x - 2) * 100 / 8
    elif x <= 17: return 200 + (x - 10) * 100 / 7
    elif x <= 34: return 300 + (x - 17) * 100 / 17
    elif x > 34: return 400 + (x - 34) * 100 / 17
    else: return 0

def get_o3_subindex(x):
    if x <= 50: return x * 50 / 50
    elif x <= 100: return 50 + (x - 50) * 50 / 50
    elif x <= 168: return 100 + (x - 100) * 100 / 68
    elif x <= 208: return 200 + (x - 168) * 100 / 40
    elif x <= 748: return 300 + (x - 208) * 100 / 539
    elif x > 748: return 400 + (x - 748) * 100 / 539
    else: return 0

def calculate_aqi(row):
    pm25_i = get_pm25_subindex(row['PM2.5']) if pd.notnull(row['PM2.5']) else 0
    pm10_i = get_pm10_subindex(row['PM10']) if pd.notnull(row['PM10']) else 0
    so2_i = get_so2_subindex(row['SO2']) if pd.notnull(row['SO2']) else 0
    no2_i = get_no2_subindex(row['NO2']) if pd.notnull(row['NO2']) else 0
    co_i = get_co_subindex(row['CO']) if pd.notnull(row['CO']) else 0
    o3_i = get_o3_subindex(row['O3']) if pd.notnull(row['O3']) else 0
    
    indices = [pm25_i, pm10_i, so2_i, no2_i, co_i, o3_i]
    # AQI requires at least one of PM2.5 or PM10 to be present and at least 3 parameters total
    # But for our ML dataset, we will simply take the max of available sub-indices
    if all(i == 0 for i in indices):
        return np.nan
    return max(indices)

def main():
    print("Starting CPCB Data Preprocessing...")
    
    all_data = []
    
    # 1. Load and merge all CSVs
    if not os.path.exists(DATA_DIR):
        print(f"Error: {DATA_DIR} directory not found.")
        return

    for file in os.listdir(DATA_DIR):
        if file.endswith(".csv"):
            filepath = os.path.join(DATA_DIR, file)
            print(f"Processing {file}...")
            
            # Extract city name from filename (e.g. City_wise_raw_data_1Day_2023_Delhi_1Day.csv)
            parts = file.split('_')
            city = "Unknown"
            for p in parts:
                if p not in ['City', 'wise', 'raw', 'data', '1Day', '2023', '2024'] and p != '' and '(' not in p:
                    city = p.replace('.csv', '')
                    break
                    
            try:
                df = pd.read_csv(filepath)
                # Filter to only the columns we need, ignore if some are missing
                cols_to_keep = {k: v for k, v in COLUMNS_MAPPING.items() if k in df.columns}
                df = df[list(cols_to_keep.keys())].rename(columns=cols_to_keep)
                df['City'] = city
                all_data.append(df)
            except Exception as e:
                print(f"Error reading {file}: {e}")

    if not all_data:
        print("No data found to process.")
        return

    master_df = pd.concat(all_data, ignore_index=True)
    
    # 2. Convert Date to datetime and sort
    master_df['Date'] = pd.to_datetime(master_df['Date'], errors='coerce')
    master_df = master_df.sort_values(by=['City', 'Date'])
    
    # 3. Clean Missing Data (Forward fill up to 3 days, then drop)
    print("Cleaning missing values...")
    # Fill numeric columns within each city
    numeric_cols = ['PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3', 'Temp', 'Humidity', 'Wind_Speed', 'Precip']
    for col in numeric_cols:
        if col in master_df.columns:
            # Interpolate missing values (limit to 3 days)
            master_df[col] = master_df.groupby('City')[col].transform(lambda x: x.interpolate(limit=3))
            
    # Drop rows that still have missing PM2.5 or PM10 (critical for AQI)
    master_df = master_df.dropna(subset=['PM2.5'])
    
    # Fill remaining NaNs with column median (fallback)
    master_df.fillna(master_df.median(numeric_only=True), inplace=True)

    # 4. Calculate AQI
    print("Calculating true AQI...")
    master_df['AQI'] = master_df.apply(calculate_aqi, axis=1)
    
    # Drop rows where AQI calculation failed
    master_df = master_df.dropna(subset=['AQI'])
    
    # 5. Save Output
    os.makedirs(os.path.dirname(OUTPUT_FILE) or '.', exist_ok=True)
    master_df.to_csv(OUTPUT_FILE, index=False)
    print(f"\nSuccessfully created {OUTPUT_FILE} with {len(master_df)} rows!")
    print("\nSample Data:")
    print(master_df.head())

if __name__ == "__main__":
    main()
