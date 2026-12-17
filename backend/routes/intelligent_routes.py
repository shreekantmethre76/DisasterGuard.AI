import backend.rag

import logging
import requests

from google.genai import errors

from fastapi import (
    APIRouter,
    HTTPException
)

from backend.schemas.request_schemas import (
    IntelligentQuestionRequest
)

from backend.services.intelligent_disaster_service import (
    intelligent_disaster_service
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/intelligent",
    tags=["Intelligent Disaster Assistant"]
)


@router.post("/ask")
def ask_intelligent(
    request: IntelligentQuestionRequest
):

    try:

        result = intelligent_disaster_service.ask(

            question=request.question,

            disaster_type=request.disaster_type,

            latitude=request.latitude,

            longitude=request.longitude,

            location_name=request.location_name,

            forecast_days=request.forecast_days,
            conversation_history=[
                 message.model_dump()
                 for message in request.conversation_history
    ]

        )

        # Validate the generated answer.

        if result.get("status") != "success":

            raise HTTPException(
                status_code=502,
                detail="Unable to generate disaster assessment."
            )

        # Validate source citations.

        citation_validation = result.get(
            "citation_validation"
        )

        if (
            not citation_validation
            or not citation_validation.get("valid")
        ):

            raise HTTPException(
                status_code=502,
                detail=(
                    "Unable to generate an answer "
                    "with valid source references. "
                    "Please try again."
                )
            )

        return result

    except HTTPException:

        raise

    except errors.APIError as error:

        error_code = getattr(
            error,
            "code",
            None
        )

        logger.error(
            "Gemini API error: %s",
            error_code
        )

        if error_code in (429, 500, 502, 503, 504):

            raise HTTPException(
                status_code=503,
                detail=(
                    "AI assistant is temporarily unavailable. "
                    "Please try again later."
                )
            )

        raise HTTPException(
            status_code=502,
            detail="AI response generation failed."
        )

    except requests.RequestException:

        logger.error(
            "External disaster data provider failed."
        )

        raise HTTPException(
            status_code=502,
            detail="External disaster data provider is unavailable."
        )

    except Exception as error:

        logger.error(
            "Intelligent assessment failed: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to complete intelligent disaster assessment."
        )