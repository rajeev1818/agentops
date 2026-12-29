from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field

class Intent(StrEnum):
    DELIVERY_DELAY = "DELIVERY_DELAY"
    ORDER_STATUS="ORDER_STATUS"
    MISSING_TRACKING="MISSING_TRACKING"
    CANCELLATION_REQUEST="CANCELLATION_REQUEST"
    RETURN_REFUND_REQUEST = "RETURN_REFUND_REQUEST"
    UNKNOWN="UNKNOWN"

class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    order_reference: str | None


class GetOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_reference: str = Field(min_length=1, max_length=64)


class GetPolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent


class Action(StrEnum):
    SUPPORT_ESCALATION = "SUPPORT_ESCALATION"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    PROPOSE_CANCELLATION = "PROPOSE_CANCELLATION"
    RETURN_REFUND_REQUEST = "RETURN_REFUND_REQUEST"


class Disposition(StrEnum):
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    ESCALATE = "ESCALATE"


class FindingCode(StrEnum):
    FULFILLMENT_STATUS = "FULFILLMENT_STATUS"
    TRACKING_STATUS = "TRACKING_STATUS"
    TRACKING_AGE_HOURS = "TRACKING_AGE_HOURS"
    STALE_THRESHOLD_HOURS = "STALE_THRESHOLD_HOURS"
    TRACKING_STALE = "TRACKING_STALE"
    TRACKING_REFERENCE = "TRACKING_REFERENCE"


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: FindingCode
    value: str | int | bool | None
    evidence_refs: list[str]


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    order_reference: str | None
    findings: list[Finding]
    recommended_action: Action
    disposition: Disposition
