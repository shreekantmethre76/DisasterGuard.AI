import logging

import requests

from fastapi import (
    APIRouter,
    HTTPException
)

from backend.schemas.request_schemas import (
    DisasterAssessmentRequest
)

from backend.services.disaster_assessment_service import (
    disaster_assessment_service
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api",
    tags=["Disaster Assessment"]
)


@router.post("/assessment")
def assess_disaster(
    request: DisasterAssessmentRequest
):

    try:

        result = disaster_assessment_service.assess_disaster(

            disaster_type=request.disaster_type,

            latitude=request.latitude,

            longitude=request.longitude,

            location_name=request.location_name,

            forecast_days=request.forecast_days

        )

        return result

    except requests.RequestException:

        logger.exception(
            "External disaster data provider failed"
        )

        raise HTTPException(
            status_code=502,
            detail="Disaster data provider is unavailable."
        )

    except Exception:

        logger.exception(
            "Disaster assessment failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to complete disaster assessment."
        )