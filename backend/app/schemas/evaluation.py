
from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.profile import Diet, City


class EvaluationRequest(BaseModel):
    diet: Diet

    allergens: list[str] = Field(
        max_length=50
    )

    city: City

    budget: int = Field(gt=0)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, value):
        return sorted({
            item.strip().lower()
            for item in value
            if item.strip()
        })


class EvaluationTokenResponse(BaseModel):
    token: str
