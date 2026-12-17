from pathlib import Path

# Project directories
BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_DIR = BASE_DIR / "models"
DATASET_DIR = BASE_DIR / "datasets"
BACKEND_DIR = BASE_DIR / "backend"

# Application configuration
APP_NAME = "DisasterGuard AI"
APP_VERSION = "1.0.0"

# Supported disaster types
DISASTER_TYPES = [
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
]

# External API endpoints
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"

HISTORICAL_WEATHER_API_URL = (
    "https://archive-api.open-meteo.com/v1/archive"
)

FLOOD_API_URL = (
    "https://flood-api.open-meteo.com/v1/flood"
)

ELEVATION_API_URL = (
    "https://api.open-meteo.com/v1/elevation"
)

EARTHQUAKE_API_URL = (
    "https://earthquake.usgs.gov/fdsnws/event/1/query"
)

# API settings
API_TIMEOUT = 30
TIMEZONE = "Asia/Kolkata"

# Model configuration
MODEL_PATHS = {
    disaster: {
        "model": MODEL_DIR / disaster /
                 f"{disaster}_xgboost.pkl",

        "features": MODEL_DIR / disaster /
                    f"{disaster}_features.pkl"
    }
    for disaster in DISASTER_TYPES
}