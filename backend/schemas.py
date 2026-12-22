from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Radius = Annotated[int, Field(ge=1, le=50)]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    income: int = Field(gt=0)
    age: int = Field(gt=0)
    rooms: float = Field(gt=0)
    bedrooms: float = Field(gt=0)
    population: int = Field(gt=0)
    occupancy: float = Field(gt=0)

    @model_validator(mode="after")
    def validate_rooms(self):
        if self.bedrooms > self.rooms:
            raise ValueError("Le nombre de chambres dépasse celui des pièces.")
        return self


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    district_id: int | None = Field(default=None, gt=0)
    location: Location | None = None
    radius: Radius = 5
    profile: Profile | None = None

    @model_validator(mode="after")
    def check_origin(self):
        if (self.district_id is None) == (self.location is None):
            raise ValueError("Indiquez un district ou une position.")
        if self.location and not self.profile:
            raise ValueError("Un nouveau profil doit être complet.")
        return self


class Curve(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    selection: Selection
    field: Literal["income", "age", "population", "rooms", "bedrooms", "occupancy"]
    minimum: float
    maximum: float


class Description(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=100)
    notes: str = Field(default="", max_length=1500)


class Study(Description):
    entries: list[Selection] = Field(min_length=1, max_length=4)
