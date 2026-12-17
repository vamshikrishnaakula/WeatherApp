from pydantic import BaseModel, ConfigDict, Field


class CreateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: str
    start_date: str
    end_date: str
    notes: str = Field(default="", max_length=500)


class UpdateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    notes: str | None = Field(default=None, max_length=500)
