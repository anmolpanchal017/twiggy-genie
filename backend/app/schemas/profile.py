
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


Diet = Literal[
    "veg",
    "jain",
    "eggetarian",
    "nonveg",
]

City = Literal[
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
]


class ProfileResponse(BaseModel):
    id: UUID
    full_name: str
    city: City | None = None
    address: str
    lat: float | None = None
    lng: float | None = None
    diet: Diet
    allergens: list[str]
    default_budget: int
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(
        default=None, min_length=2, max_length=100
    )

    city: City | None = None

    address: str | None = Field(
        default=None, max_length=500
    )

    lat: float | None = Field(
        default=None, ge=-90, le=90
    )

    lng: float | None = Field(
        default=None, ge=-180, le=180
    )

    diet: Diet | None = None

    allergens: list[str] | None = None

    default_budget: int | None = Field(
        default=None, gt=0
    )

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, value):
        if value is None:
            return None

        return sorted({
            item.strip().lower()
            for item in value
            if item.strip()
        })
