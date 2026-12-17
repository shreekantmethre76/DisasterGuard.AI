
import logging
import time

from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, HTTPException, Query

import requests

from backend.services.forecast_service import forecast_service


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["Weather"]
)


# Weather cache configuration
CACHE_TTL = 300
MAX_CACHE_ENTRIES = 1000

weather_cache = OrderedDict()
cache_lock = Lock()


@router.get("/weather")
def get_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    forecast_days: int = Query(default=7, ge=1, le=7)
):

    cache_key = (
        round(latitude, 4),
        round(longitude, 4),
        forecast_days
    )

    try:

        with cache_lock:

            cached = weather_cache.get(cache_key)

            if cached:

                saved_at, result = cached

                if time.monotonic() - saved_at < CACHE_TTL:

                    weather_cache.move_to_end(cache_key)

                    return {
                        "status": "success",
                        **result,
                        "cached": True
                    }

                weather_cache.pop(cache_key, None)

        result = forecast_service.get_forecast_summary(
            latitude=cache_key[0],
            longitude=cache_key[1],
            forecast_days=forecast_days
        )

        with cache_lock:

            weather_cache[cache_key] = (
                time.monotonic(),
                result
            )

            weather_cache.move_to_end(cache_key)

            while len(weather_cache) > MAX_CACHE_ENTRIES:

                weather_cache.popitem(last=False)

        return {
            "status": "success",
            **result,
            "cached": False
        }

    except requests.RequestException:

        logger.exception("Weather API request failed")

        raise HTTPException(
            status_code=502,
            detail="Weather data provider is unavailable."
        )

    except Exception:

        logger.exception("Weather forecast processing failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve weather forecast."
        )
