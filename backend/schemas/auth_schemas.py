
# DisasterGuard AI - Authentication Schemas

import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


class AuthBaseRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


class SendOTPRequest(AuthBaseRequest):

    email: str = Field(
        min_length=5,
        max_length=254
    )

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):

        value = value.strip().lower()

        pattern = (
            r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
        )

        if not re.fullmatch(pattern, value):

            raise ValueError(
                "Invalid email address."
            )

        return value


class VerifyOTPRequest(SendOTPRequest):

    otp: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )
