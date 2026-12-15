from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class RelevanceCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["useful","not_useful","withdraw","wrong_source","duplicate","expose","enable","standard","reset","assisted"]
    event_id: int | None = Field(None,gt=0)
    alert_id: int | None = Field(None,gt=0)
    portfolio_id: int | None = Field(None,gt=0)
    exposure_id: int | None = Field(None,gt=0)
    shown: list[int] = Field(default_factory=list,max_length=100)
