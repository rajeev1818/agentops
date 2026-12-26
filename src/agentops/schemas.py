from enum import StrEnum
from pydantic import BaseModel, ConfigDict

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