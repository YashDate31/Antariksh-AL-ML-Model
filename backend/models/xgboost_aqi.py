"""
=================================================================
ANTARIKSH AI  XGBoost AQI Prediction Model
Bharatiya Antariksh Hackathon 2026  Problem 3

Feature Set (12 features):
  Pollutants: PM2.5, PM10, NO2, SO2, CO, O3 (from CPCB)
  Weather:    Temp, Humidity, Wind_Speed, Precip (from ERA5/CPCB)
  Temporal:   Month, DayOfWeek

Target: Surface AQI (Calculated from CPCB Sub-indices)
=================================================================
"""

import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.metrics import mean_absolute_error, r2_score
import json
import os

#  ALL FEATURES 
FEATURES = [
    'PM2.5', 'PM10', 'NO2', 'SO2', 'CO', 'O3',    # Ground Pollutants
    'Temp', 'Humidity', 'Wind_Speed', 'Precip',   # Weather
    'Month', 'DayOfWeek'                          # Temporal
]

TARGET = 'AQI'

def generate_synthetic_dataset(n=2000):
    """Fallback synthetic dataset if real data is missing."""
    np.random.seed(42)
    
    data = {
        'PM2.5':      np.random.lognormal(3.5, 0.8, n),
        'PM10':       np.random.lognormal(4.2, 0.7, n),
        'NO2':        np.random.lognormal(2.8, 0.6, n),
        'SO2':        np.random.lognormal(1.8, 0.5, n),
        'CO':         np.random.lognormal(-1.2, 0.8, n),
        'O3':         np.random.uniform(10, 80, n),
        'Temp':       np.random.uniform(15, 42, n),
        'Humidity':   np.random.uniform(20, 95, n),
        'Wind_Speed': np.abs(np.random.normal(3, 2, n)),
        'Precip':     np.abs(np.random.exponential(0.005, n)),
        'Month':      np.random.randint(1, 13, n),
        'DayOfWeek':  np.random.randint(0, 7, n)
    }
    
    df = pd.DataFrame(data)
    
    # Realistic AQI label generation
    df[TARGET] = (
        df['PM2.5'] * 1.5 +
        df['PM10']  * 0.8 +
        df['NO2']   * 1.2 +
        df['CO']    * 20 +
        df['Temp']  * 0.5 -
        df['Wind_Speed'] * 8 -
        df['Precip'] * 300 +
        np.random.normal(0, 15, n)
    ).clip(0, 500)
    
    return df

def load_real_dataset(csv_path='backend/data_pipeline/cpcb_merged_dataset.csv'):
    """Load real CPCB merged dataset if available."""
    if os.path.exists(csv_path):
        print(f"   Loading real CPCB dataset from {csv_path}")
        df = pd.read_csv(csv_path)
        
        # Ensure temporal features exist
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date'])
            df['Month'] = df['Date'].dt.month
            df['DayOfWeek'] = df['Date'].dt.dayofweek
        else:
            print("   Warning: 'Date' column missing, adding dummy temporal features.")
            df['Month'] = 1
            df['DayOfWeek'] = 1
            
        # Drop rows with NaNs in required features
        df = df.dropna(subset=FEATURES + [TARGET])
        return df
    else:
        print(f"    Real dataset not found at {csv_path}")
        return None

def train_model():
    print("=" * 60)
    print("  ANTARIKSH AI  XGBoost AQI Model Training")
    print("=" * 60)
    
    # Load dataset
    df = load_real_dataset()
    if df is None:
        print("\n  Using synthetic dataset for demonstration...")
        df = generate_synthetic_dataset(n=2000)
    
    print(f"\n  Dataset shape: {df.shape}")
    print(f"  Features: {FEATURES}")
    
    X = df[FEATURES]
    y = df[TARGET]
    
    # Train / Test split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    print(f"\n  Train: {len(X_train)} | Test: {len(X_test)} samples")
    
    # XGBoost Model with parameters optimized for the real CPCB dataset
    model = xgb.XGBRegressor(
        n_estimators    = 300,
        learning_rate   = 0.05,
        max_depth       = 8,
        subsample       = 0.8,
        colsample_bytree= 0.8,
        min_child_weight= 3,
        reg_alpha       = 0.5,
        reg_lambda      = 1.5,
        random_state    = 42,
        n_jobs          = -1,
        verbosity       = 0
    )
    
    print("\n  Training XGBoost Regressor...")
    model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)
    
    # Evaluation
    preds = model.predict(X_test)
    mae   = mean_absolute_error(y_test, preds)
    r2    = r2_score(y_test, preds)
    
    print(f"\n  ")
    print(f"    MAE  : {mae:>6.2f}   (target < 20) {'[PASS]' if mae < 20 else '[WARN]'}  ")
    print(f"    R2   : {r2:>6.3f}   (target > 0.80) {'[PASS]' if r2 > 0.8 else '[WARN]'} ")
    print(f"  ")
    
    # Feature importance
    importance = dict(zip(FEATURES, model.feature_importances_.tolist()))
    importance_sorted = sorted(importance.items(), key=lambda x: x[1], reverse=True)
    
    print("\n  Feature Importance (XGBoost):")
    for feat, imp in importance_sorted:
        bar = '#' * int(imp * 40)
        print(f"    {feat:<15} {bar} {imp:.4f}")
    
    # Save model
    os.makedirs('backend/models', exist_ok=True)
    model.save_model('backend/models/xgboost_aqi_v2.json')
    print(f"\n   Model saved -> backend/models/xgboost_aqi_v2.json")
    
    # Save feature importance for Dashboard
    os.makedirs('frontend-dashboard/public', exist_ok=True)
    with open('frontend-dashboard/public/feature_importance.json', 'w') as f:
        json.dump({'features': importance, 'mae': float(mae), 'r2': float(r2)}, f, indent=2)
    print(f"   Metrics saved -> frontend-dashboard/public/feature_importance.json")
    
    return model, mae, r2, importance_sorted

def predict_for_city(model, city, lat, lon, conditions: dict):
    """Real-time point prediction for a single city/location."""
    row = pd.DataFrame([conditions])
    row = row[FEATURES]
    aqi = float(model.predict(row)[0])
    aqi = max(0, min(500, aqi))
    print(f"\n   {city} ({lat}N, {lon}E) -> Predicted AQI: {aqi:.1f}")
    return aqi

if __name__ == "__main__":
    model, mae, r2, imp = train_model()
    
    # Demo prediction for Delhi (high pollution conditions)
    print("\n\n   Live Prediction Demo")
    predict_for_city(model, 'Delhi', 28.7, 77.1, {
        'PM2.5': 150, 'PM10': 280, 'NO2': 42, 'SO2': 18, 'CO': 1.2, 'O3': 25, 
        'Temp': 32, 'Humidity': 55, 'Wind_Speed': 1.2, 'Precip': 0.0,
        'Month': 11, 'DayOfWeek': 2
    })
    
    predict_for_city(model, 'Bengaluru', 12.9, 77.6, {
        'PM2.5': 35, 'PM10': 60, 'NO2': 12, 'SO2': 4, 'CO': 0.2, 'O3': 42,
        'Temp': 27, 'Humidity': 72, 'Wind_Speed': 4.5, 'Precip': 0.001,
        'Month': 6, 'DayOfWeek': 6
    })
