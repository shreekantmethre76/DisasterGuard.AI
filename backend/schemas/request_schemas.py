from typing import Literal
from pydantic import Field

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator
)


# Supported disaster types.

DisasterType = Literal[
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
]


# Common request configuration.

class BaseRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False
    )


# Location request.

class LocationRequest(BaseRequest):

    latitude: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Location latitude"
    )

    longitude: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Location longitude"
    )

    location_name: str | None = Field(
        default=None,
        max_length=150,
        description="Optional location name"
    )

    @field_validator("location_name")
    @classmethod
    def validate_location_name(cls, value):

        if value is not None:

            value = value.strip()

            if not value:
                return None

        return value


# Weather forecast request.

class WeatherRequest(LocationRequest):

    forecast_days: int = Field(
        default=7,
        ge=1,
        le=7,
        description="Number of forecast days"
    )


# Disaster assessment request.

class DisasterAssessmentRequest(WeatherRequest):

    disaster_type: DisasterType = Field(
        ...,
        description="Type of disaster to assess"
    )

    @field_validator(
        "disaster_type",
        mode="before"
    )
    @classmethod
    def normalize_disaster_type(cls, value):

        if isinstance(value, str):

            return value.strip().lower()

        return value


# General RAG question request.

class RAGQuestionRequest(BaseRequest):

    disaster_type: DisasterType

    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Disaster-related question"
    )

    @field_validator(
        "disaster_type",
        mode="before"
    )
    @classmethod
    def normalize_disaster_type(cls, value):

        if isinstance(value, str):

            return value.strip().lower()

        return value


# Location-specific intelligent assistant request.

class ConversationMessage(BaseRequest):

    role: Literal["user", "assistant"]

    content: str = Field(
        min_length=1,
        max_length=4000
    )


class IntelligentQuestionRequest(
    DisasterAssessmentRequest
):

    question: str = Field(
        min_length=1,
        max_length=2000
    )

    conversation_history: list[ConversationMessage] = Field(
        default_factory=list,
        max_length=6
    )