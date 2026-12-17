import logging

from fastapi import (
    APIRouter,
    HTTPException,
    Query
)

import requests

from backend.services.forecast_service import (
    forecast_service
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api",
    tags=["Weather"]
)


@router.get("/weather")
def get_weather(

    latitude: float = Query(
        ...,
        ge=-90,
        le=90
    ),

    longitude: float = Query(
        ...,
        ge=-180,
        le=180
    ),

    forecast_days: int = Query(
        default=7,
        ge=1,
        le=7
    )

):

    try:

        result = forecast_service.get_forecast_summary(
            latitude=latitude,
            longitude=longitude,
            forecast_days=forecast_days
        )

        return {

            "status": "success",

            **result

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