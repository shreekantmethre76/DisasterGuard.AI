
# DisasterGuard AI - Notification Request Schemas

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


DisasterType = Literal[
    "flood",
    "earthquake",
    "cyclone",
    "landslide"
]


class NotificationBaseRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False
    )


class SubscriptionRequest(NotificationBaseRequest):

    name: str = Field(
        min_length=2,
        max_length=100
    )

    location_name: str = Field(
        min_length=2,
        max_length=150
    )

    latitude: float = Field(
        ge=-90,
        le=90
    )

    longitude: float = Field(
        ge=-180,
        le=180
    )

    disaster_types: list[DisasterType] = Field(
        min_length=1,
        max_length=4
    )

    forecast_days: int = Field(
        default=7,
        ge=1,
        le=7,
        strict=True
    )

    email_enabled: Literal[True] = True

    sms_enabled: Literal[False] = False

    consent: Literal[True]

    @field_validator("disaster_types")
    @classmethod
    def validate_disaster_types(cls, value):

        return sorted(set(value))

    @field_validator("consent", mode="before")
    @classmethod
    def validate_consent(cls, value):

        if value is not True:

            raise ValueError(
                "Explicit notification consent is required."
            )

        return value


class UnsubscribeRequest(NotificationBaseRequest):

    subscriber_id: int = Field(
        gt=0,
        strict=True
    )
