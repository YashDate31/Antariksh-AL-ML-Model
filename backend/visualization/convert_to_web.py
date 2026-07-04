import rasterio
import numpy as np
import json
import os
from PIL import Image
import colorsys

INPUT_TIF = "backend/data_pipeline/India_AQI_Prediction.tif"
OUTPUT_PNG = "frontend-dashboard/public/aqi_overlay.png"
OUTPUT_JSON = "frontend-dashboard/public/aqi_bounds.json"

# AQI Color Scale: Good → Very Poor (EPA standard colors)
AQI_COLORMAP = [
    (0,   50,  [0, 228, 0]),       # Good - Green
    (51,  100, [255, 255, 0]),     # Moderate - Yellow
    (101, 150, [255, 126, 0]),     # Unhealthy for Sensitive - Orange
    (151, 200, [255, 0, 0]),       # Unhealthy - Red
    (201, 300, [143, 63, 151]),    # Very Unhealthy - Purple
    (301, 500, [126, 0, 35]),      # Hazardous - Maroon
]

def aqi_to_rgba(value):
    """Convert a numeric AQI value to an RGBA color."""
    # Clamp to AQI scale
    value = max(0, min(500, float(value)))
    
    for low, high, color in AQI_COLORMAP:
        if low <= value <= high:
            t = (value - low) / max(1, (high - low))
            if AQI_COLORMAP.index((low, high, color)) < len(AQI_COLORMAP) - 1:
                next_color = AQI_COLORMAP[AQI_COLORMAP.index((low, high, color)) + 1][2]
                r = int(color[0] + t * (next_color[0] - color[0]))
                g = int(color[1] + t * (next_color[1] - color[1]))
                b = int(color[2] + t * (next_color[2] - color[2]))
            else:
                r, g, b = color
            return (r, g, b, 200)  # 200 = semi-transparent alpha
    return (0, 0, 0, 0)  # Transparent (no data)

def convert_tif_to_web_overlay():
    if not os.path.exists(INPUT_TIF):
        print(f"ERROR: {INPUT_TIF} not found. Run predict_raster.py first.")
        return
    
    os.makedirs("frontend-dashboard/public", exist_ok=True)
    
    print(f"Opening AQI prediction raster: {INPUT_TIF}")
    with rasterio.open(INPUT_TIF) as src:
        aqi_data = src.read(1).astype(np.float32)  # Read first band
        bounds = src.bounds
        
        print(f"Image: {src.width}x{src.height} pixels")
        print(f"Bounds: {bounds}")
        
        # Normalize: scale prediction output to AQI range (0-500)
        # Raw XGBoost outputs are in arbitrary range, scale to 0-500
        valid_mask = aqi_data > -9999
        if valid_mask.any():
            vmin = np.percentile(aqi_data[valid_mask], 2)
            vmax = np.percentile(aqi_data[valid_mask], 98)
            aqi_normalized = np.clip((aqi_data - vmin) / max(1e-6, vmax - vmin) * 400 + 50, 0, 500)
        else:
            aqi_normalized = np.zeros_like(aqi_data)
        
        # Create RGBA image
        height, width = aqi_data.shape
        rgba_img = np.zeros((height, width, 4), dtype=np.uint8)
        
        print("Applying EPA AQI color scale to every pixel...")
        for y in range(height):
            for x in range(width):
                if valid_mask[y, x]:
                    rgba_img[y, x] = aqi_to_rgba(aqi_normalized[y, x])
        
        # Save the PNG overlay
        img = Image.fromarray(rgba_img, 'RGBA')
        img.save(OUTPUT_PNG)
        print(f"Saved colored AQI overlay: {OUTPUT_PNG}")
        
        # Save geographic bounds as JSON for the frontend to position the image on the map
        bounds_data = {
            "west": bounds.left,
            "south": bounds.bottom,
            "east": bounds.right,
            "north": bounds.top,
            "aqi_stats": {
                "min": float(np.min(aqi_normalized[valid_mask])),
                "max": float(np.max(aqi_normalized[valid_mask])),
                "mean": float(np.mean(aqi_normalized[valid_mask]))
            }
        }
        
        with open(OUTPUT_JSON, "w") as f:
            json.dump(bounds_data, f, indent=2)
        print(f"Saved geographic bounds: {OUTPUT_JSON}")
    
    print("=" * 60)
    print("SUCCESS: Web overlay files are ready in frontend-dashboard/public/")
    print("The Next.js dashboard will now display the real India AQI Map!")
    print("=" * 60)

if __name__ == "__main__":
    convert_tif_to_web_overlay()
