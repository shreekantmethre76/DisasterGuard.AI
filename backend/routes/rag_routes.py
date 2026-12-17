import backend.rag

import logging

from fastapi import (
    APIRouter,
    HTTPException
)

from backend.schemas.request_schemas import (
    RAGQuestionRequest
)

from backend.rag.rag_service import (
    rag_service
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/rag",
    tags=["RAG Assistant"]
)


@router.post("/ask")
def ask_rag(
    request: RAGQuestionRequest
):

    try:

        result = rag_service.ask(

            question=request.question,

            disaster_type=request.disaster_type

        )

        # Return gracefully when information is unavailable.

        if result["status"] == "insufficient_information":

            return result

        # Validate generated citations.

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

    except Exception as error:

        logger.error(
            "RAG request failed: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate disaster guidance."
        )