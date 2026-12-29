
from dataclasses import dataclass

from agentops.schemas import GetOrderArgs, GetPolicyArgs

@dataclass(frozen=True)
class ToolSpec:
    name: str
    version: str
    arguments_schema: type
    allowed_intents: tuple[str, ...]

registry: dict[str, ToolSpec] = {
    "get_order": ToolSpec(
        name="get_order",
        version="1.0",
        arguments_schema=GetOrderArgs,
        allowed_intents=("DELIVERY_DELAY", "ORDER_STATUS", "MISSING_TRACKING", "CANCELLATION_REQUEST"),
    ),
    "get_tracking": ToolSpec(
        name="get_tracking",
        version="1.0",
        arguments_schema=GetOrderArgs,
        allowed_intents=("DELIVERY_DELAY", "MISSING_TRACKING"),
    ),
    "get_policy": ToolSpec(
        name="get_policy",
        version="1.0",
        arguments_schema=GetPolicyArgs,
        allowed_intents=("DELIVERY_DELAY", "CANCELLATION_REQUEST", "MISSING_TRACKING"),
    ),
}
