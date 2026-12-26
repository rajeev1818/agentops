from pydantic import ValidationError

from agentops.fixtures import ORDERS, POLICIES, TRACKING, Order, Policy, Tracking
from agentops.schemas import GetOrderArgs, GetPolicyArgs


def get_order(
    order_reference: str, tenant_id: str, customer_id: str
) -> Order | None:
    return next(
        (
            order for order in ORDERS
            if order.reference == order_reference
            and order.tenant_id == tenant_id
            and order.customer_id == customer_id
        ),
        None,
    )


def get_tracking(
    order_reference: str, tenant_id: str, customer_id: str
) -> Tracking | None:
    order = get_order(order_reference, tenant_id, customer_id)
    if order is None or order.tracking_ref is None:
        return None
    return next((t for t in TRACKING if t.tracking_ref == order.tracking_ref), None)


def get_policy(intent: str, tenant_id: str) -> Policy | None:
    return next(
        (p for p in POLICIES if p.intent == intent and p.tenant_id == tenant_id),
        None,
    )


def dispatch_tool(
    call_id: str,
    name: str,
    arguments: object,
    *,
    tenant_id: str,
    customer_id: str,
) -> dict:
    if name not in {"get_order", "get_tracking", "get_policy"}:
        return {"call_id": call_id, "error": "UNKNOWN_TOOL"}

    try:
        args = (
            GetPolicyArgs.model_validate(arguments)
            if name == "get_policy"
            else GetOrderArgs.model_validate(arguments)
        )
    except ValidationError:
        return {"call_id": call_id, "error": "INVALID_ARGUMENTS"}

    if isinstance(args, GetPolicyArgs):
        policy = get_policy(args.intent, tenant_id)
        if policy is None:
            return {"call_id": call_id, "error": "POLICY_UNAVAILABLE"}
        return {
            "call_id": call_id,
            "result": {
                "policy_id": policy.policy_id,
                "version": policy.version,
                "intent": policy.intent,
                "stale_threshold_hours": policy.stale_threshold_hours,
            },
        }

    order = get_order(args.order_reference, tenant_id, customer_id)
    if order is None:
        return {"call_id": call_id, "error": "ORDER_UNAVAILABLE"}

    if name == "get_order":
        return {
            "call_id": call_id,
            "result": {
                "order_id": order.order_id,
                "version": order.version,
                "reference": order.reference,
                "fulfillment_status": order.fulfillment_status,
            },
        }

    tracking = get_tracking(args.order_reference, tenant_id, customer_id)
    if tracking is None:
        return {"call_id": call_id, "error": "TRACKING_UNAVAILABLE"}
    return {
        "call_id": call_id,
        "result": {
            "order_reference": order.reference,
            "tracking_ref": tracking.tracking_ref,
            "status": tracking.status,
            "last_update": tracking.last_update.isoformat(),
        },
    }
