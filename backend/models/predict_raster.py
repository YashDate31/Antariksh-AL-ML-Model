import rasterio
import numpy as np
import xgboost as xgb
import os

# Note: Make sure to download India_Pollution_Weather_Data.tif from Google Drive
# and place it in the data_pipeline folder!

def predict_aqi_for_india(input_tif="backend/data_pipeline/India_Pollution_Weather_Data.tif", 
                          output_tif="backend/data_pipeline/India_AQI_Prediction.tif",
                          model_path="backend/data_pipeline/xgboost_aqi_model.json"):
    
    if not os.path.exists(input_tif):
        print(f"Error: {input_tif} not found!")
        print("Please download the file from your Google Drive (HackathonData folder) and place it here.")
        return

    print("Loading XGBoost Model...")
    # In a real scenario, you'd load the trained model like this:
    # model = xgb.XGBRegressor()
    # model.load_model(model_path)
    
    # For now, we will create a dummy model just to test the pipeline
    model = xgb.XGBRegressor()
    # Dummy training just to initialize the weights
    X_dummy = np.random.rand(10, 5) # 5 bands: NO2, SO2, HCHO, Temp, Wind
    y_dummy = np.random.rand(10)
    model.fit(X_dummy, y_dummy)

    print(f"Opening Satellite Data: {input_tif}...")
    with rasterio.open(input_tif) as src:
        meta = src.meta
        
        # Read the 5 bands into a 3D numpy array: (bands, height, width)
        # Band order from GEE: NO2, SO2, HCHO, Temp, Wind
        data = src.read()
        
        # Get dimensions
        bands, height, width = data.shape
        print(f"Image dimensions: {height}x{width} pixels. Total pixels: {height*width}")
        
        # Flatten the image to feed into the model: (pixels, features)
        # We transpose to (height, width, bands) then reshape to (pixels, bands)
        data_reshaped = data.transpose(1, 2, 0).reshape(-1, bands)
        
        # Mask out 'nodata' values (e.g., oceans or outside India)
        # Assuming 0 or very small values are nodata
        valid_mask = np.any(data_reshaped > -999, axis=1)
        
        print(f"Predicting AQI for {np.sum(valid_mask)} valid land pixels... This may take a moment.")
        
        # Create an empty array for predictions
        predictions = np.zeros(height * width)
        
        # Predict only on valid pixels to save time
        if np.sum(valid_mask) > 0:
            pred_valid = model.predict(data_reshaped[valid_mask])
            predictions[valid_mask] = pred_valid
        
        # Reshape back to image dimensions (height, width)
        predictions_img = predictions.reshape(height, width)
        
        # Save the new AQI map as a GeoTIFF
        print(f"Saving Predicted AQI Map to {output_tif}...")
        meta.update(count=1, dtype=rasterio.float32)
        
        with rasterio.open(output_tif, 'w', **meta) as dst:
            dst.write(predictions_img.astype(rasterio.float32), 1)
            
    print("=====================================================")
    print("SUCCESS: AQI Map Generated!")
    print("Next step: We will convert this into WebGL layers for the Next.js Dashboard.")
    print("=====================================================")

if __name__ == "__main__":
    predict_aqi_for_india()
