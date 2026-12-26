from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field

class Intent(StrEnum):
    DELIVERY_DELAY = "DELIVERY_DELAY"
    ORDER_STATUS="ORDER_STATUS"
    MISSING_TRACKING="MISSING_TRACKING"
    CANCELLATION_REQUEST="CANCELLATION_REQUEST"
    UNKNOWN="UNKNOWN"

class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    order_reference: str | None


class GetOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_reference: str = Field(min_length=1, max_length=64)
