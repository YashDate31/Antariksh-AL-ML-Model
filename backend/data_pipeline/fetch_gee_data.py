"""
=================================================================
ANTARIKSH AI  Complete Data Acquisition Pipeline
Bharatiya Antariksh Hackathon 2026  Problem 3

Datasets Used:
  1. Sentinel-5P TROPOMI   NO2, SO2, CO, O3, HCHO
  2. MODIS MCD19A2         AOD (proxy for INSAT-3D, pending MOSDAC access)
  3. MODIS/VIIRS FIRMS     Fire radiative power (active fire count)
  4. ERA5 Land             Temperature, Wind U/V, Humidity, Rainfall
  5. FAO GAUL              India boundary polygon

All exports go to Google Drive folder: HackathonData/
=================================================================
"""

import ee
import json

#  INITIALIZE 
ee.Initialize(project='chat-bot-469914')
print(" Google Earth Engine initialized.")

#  CONFIGURATION 
DRIVE_FOLDER = 'HackathonData'
START_DATE   = '2024-01-01'
END_DATE     = '2024-01-31'   # Full month  change as needed
SCALE        = 10000           # 10 km resolution

# India boundary
india = ee.FeatureCollection("FAO/GAUL/2015/level0") \
          .filter(ee.Filter.eq('ADM0_NAME', 'India'))
india_geom = india.geometry()


#  HELPER 
def monthly_mean(collection_id, band, start, end, scale_factor=1.0):
    img = ee.ImageCollection(collection_id) \
             .filterDate(start, end) \
             .select(band) \
             .mean() \
             .multiply(scale_factor) \
             .clip(india_geom)
    return img


def export(image, name, description=None):
    task = ee.batch.Export.image.toDrive(
        image       = image,
        description = description or name,
        folder      = DRIVE_FOLDER,
        fileNamePrefix = name,
        region      = india_geom,
        scale       = SCALE,
        crs         = 'EPSG:4326',
        maxPixels   = 1e10
    )
    task.start()
    print(f"   Export queued: {name}")
    return task


# 
# 1.  SENTINEL-5P TROPOMI   All 5 pollutants
# 
print("\n [1/5] Sentinel-5P TROPOMI Pollutants ")

no2  = monthly_mean("COPERNICUS/S5P/OFFL/L3_NO2",
                    'tropospheric_NO2_column_number_density', START_DATE, END_DATE)

so2  = monthly_mean("COPERNICUS/S5P/OFFL/L3_SO2",
                    'SO2_column_number_density', START_DATE, END_DATE)

co   = monthly_mean("COPERNICUS/S5P/OFFL/L3_CO",
                    'CO_column_number_density', START_DATE, END_DATE)

o3   = monthly_mean("COPERNICUS/S5P/OFFL/L3_O3",
                    'O3_column_number_density', START_DATE, END_DATE)

hcho = monthly_mean("COPERNICUS/S5P/OFFL/L3_HCHO",
                    'tropospheric_HCHO_column_number_density', START_DATE, END_DATE)

# Stack all S5P bands into one multi-band image
s5p_stack = ee.Image([no2, so2, co, o3, hcho]) \
              .rename(['NO2', 'SO2', 'CO', 'O3', 'HCHO'])

export(s5p_stack, 'S5P_All_Pollutants_India', 'Sentinel5P_All_Pollutants')


# 
# 2.  AOD   MODIS MCD19A2 (proxy for INSAT-3D AOD)
#     NOTE: For INSAT-3D AOD, manually download from:
#           https://www.mosdac.gov.in/insat-3d-data-products
#           then upload to GEE Assets for ingestion.
# 
print("\n [2/5] MODIS AOD (INSAT-3D proxy) ")

aod_047 = monthly_mean("MODIS/061/MCD19A2_GRANULES",
                        'Optical_Depth_047', START_DATE, END_DATE,
                        scale_factor=0.001)   # DN  physical units

aod_055 = monthly_mean("MODIS/061/MCD19A2_GRANULES",
                        'Optical_Depth_055', START_DATE, END_DATE,
                        scale_factor=0.001)

aod_stack = ee.Image([aod_047, aod_055]).rename(['AOD_047', 'AOD_055'])
export(aod_stack, 'MODIS_AOD_India', 'MODIS_AOD_India')


# 
# 3.  FIRE DATA   MODIS Active Fire (FIRMS)
#     Also: https://firms.modaps.eosdis.nasa.gov/active_fire/
# 
print("\n-- [3/5] MODIS/VIIRS Active Fire Count --")

# MODIS Terra -- Fire Radiative Power (MOD14A1)
modis_fire = ee.ImageCollection("MODIS/061/MOD14A1") \
                .filterDate(START_DATE, END_DATE) \
                .select('MaxFRP')
modis_frp_mean = modis_fire.mean().clip(india_geom)

# VIIRS FIRMS fire detections (SUOMI NPP)
viirs_fire = ee.ImageCollection("NASA/LANCE/FIRMS/VIIRS_SNPP_NRT") \
                .filterDate(START_DATE, END_DATE) \
                .select('bright_ti4')
viirs_mean = viirs_fire.mean().clip(india_geom)

fire_stack = ee.Image([modis_frp_mean, viirs_mean]).rename(['MODIS_FRP', 'VIIRS_BrightTemp'])
export(fire_stack, 'Fire_Activity_India', 'Fire_Activity_India')


# 
# 4.  ERA5 LAND   Meteorological Reanalysis
#     Full reference: https://cds.climate.copernicus.eu/
# 
print("\n [4/5] ERA5 Meteorological Fields ")

era5 = ee.ImageCollection("ECMWF/ERA5_LAND/DAILY_AGGR") \
          .filterDate(START_DATE, END_DATE) \
          .mean()

temp     = era5.select('temperature_2m')           # K (subtract 273.15 for C)
dewpoint = era5.select('dewpoint_temperature_2m')  # for humidity
wind_u   = era5.select('u_component_of_wind_10m')  # m/s
wind_v   = era5.select('v_component_of_wind_10m')  # m/s
precip   = era5.select('total_precipitation_sum')  # m/day

# Wind speed magnitude
wind_speed = wind_u.pow(2).add(wind_v.pow(2)).sqrt().rename('wind_speed_10m')

era5_stack = ee.Image([temp, dewpoint, wind_u, wind_v, wind_speed, precip]) \
               .rename(['Temp_2m', 'Dewpoint_2m', 'Wind_U', 'Wind_V', 'Wind_Speed', 'Precip']) \
               .clip(india_geom)

export(era5_stack, 'ERA5_Weather_India', 'ERA5_Weather_India')


# 
# 5.  MEGA COMBINED STACK   All features in one export
#     Used directly by XGBoost for pixel-level AQI prediction
# 
print("\n [5/5] Combined Feature Stack (for XGBoost) ")

combined = ee.Image([s5p_stack, aod_stack, fire_stack, era5_stack]).clip(india_geom)
export(combined, 'India_All_Features_Stack', 'India_All_Features_XGBoost_Input')


print("""

  ALL 5 EXPORT TASKS STARTED on Google Earth Engine!

Files will appear in Google Drive  HackathonData/ in ~10 minutes:

   S5P_All_Pollutants_India.tif     NO2, SO2, CO, O3, HCHO
   MODIS_AOD_India.tif              AOD 0.47m & 0.55m
   Fire_Activity_India.tif          MODIS FRP + VIIRS BrightTemp
   ERA5_Weather_India.tif           Temp, Wind, Humidity, Precip
   India_All_Features_Stack.tif     ALL features combined


  INSAT-3D AOD Note:
    Download from https://www.mosdac.gov.in/insat-3d-data-products
    Upload to GEE Assets, then we'll swap MODIS AOD for it.

""")

