from fastapi import APIRouter

from backend.services.model_loader import (
    model_loader
)


router = APIRouter(
    prefix="/api",
    tags=["Models"]
)


@router.get("/models")
def get_models():

    model_status = model_loader.get_model_status()

    total_models = 4

    loaded_models = len(model_loader.models)

    return {

        "status": "success",

        "total_models": total_models,

        "loaded_models": loaded_models,

        "all_models_loaded": (
            loaded_models == total_models
        ),

        "models": model_status

    }