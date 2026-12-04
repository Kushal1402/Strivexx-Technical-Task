from typing import Literal

from pydantic import BaseModel


class HealthOut(BaseModel):
    status: Literal["ok"]
    db: Literal["ok"]


class MessageOut(BaseModel):
    """A plain confirmation, for 202 responses that have nothing else to return."""

    detail: str
