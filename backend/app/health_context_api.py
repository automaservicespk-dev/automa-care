from typing import Annotated, Literal

from pydantic import Field, StrictBool, field_validator

from .profile_api import StrictModel

SyntheticLabel = Annotated[str, Field(pattern=r"^synthetic_[a-z0-9_]{1,22}$")]
SupportNeed = Literal["interpreter", "accessible_format"]


class HealthContextCreate(StrictModel):
    conditions: list[SyntheticLabel] = Field(default_factory=list, max_length=8)
    medications: list[SyntheticLabel] = Field(default_factory=list, max_length=8)
    allergies: list[SyntheticLabel] = Field(default_factory=list, max_length=8)
    support_needs: list[SupportNeed] = Field(default_factory=list, max_length=2)
    communication_style: Literal["standard", "step_by_step"] = "standard"
    synthetic_only: StrictBool
    consent: StrictBool
    consent_version: Literal["synthetic-health-context-v1"]

    @field_validator("synthetic_only", "consent")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Explicit synthetic context consent required")
        return value

    @field_validator("conditions", "medications", "allergies", "support_needs")
    @classmethod
    def unique(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Duplicate entries")
        return value
