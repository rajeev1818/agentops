from pydantic import ValidationError

from agentops.fixtures import ORDERS, POLICIES, TRACKING, Order, Policy, Tracking
from agentops.schemas import GetOrderArgs, GetPolicyArgs, Intent
from agentops.tool_registry import registry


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
    version: str = "1.0",
    workflow_intent: Intent
) -> dict:
    spec = registry.get(name)
    if spec is None:
        return {"call_id": call_id, "error": "UNKNOWN_TOOL"}
    if spec.version != version:
        return {"call_id": call_id, "error": "UNSUPPORTED_VERSION"}
    if workflow_intent not in spec.allowed_intents:
        return {"call_id": call_id, "error": "TOOL_NOT_ALLOWED"}

    try:
        args = (
            spec.arguments_schema.model_validate(arguments)
        )
    except ValidationError:
        return {"call_id": call_id, "error": "INVALID_ARGUMENTS"}

    if isinstance(args, GetPolicyArgs):
        if args.intent != workflow_intent:
            return {"call_id": call_id, "error": "TOOL_NOT_ALLOWED"}
        policy = get_policy(args.intent, tenant_id)
        if policy is None:
            return {"call_id": call_id, "error": "POLICY_UNAVAILABLE"}
        if args.intent == Intent.MISSING_TRACKING:
            return {
                "call_id": call_id,
                "evidence_refs": {
                    "allow_missing_tracking_review": (
                        f"policy:{policy.policy_id}:v{policy.version}:allow_missing_tracking_review"
                    ),
                },
                "result": {
                    "policy_id": policy.policy_id,
                    "version": policy.version,
                    "intent": policy.intent,
                    "allow_missing_tracking_review": policy.allow_missing_tracking_review,
                },
            }
        if args.intent == Intent.CANCELLATION_REQUEST:
            return {
                "call_id": call_id,
                "evidence_refs": {
                    "allow_cancellation_proposal": (
                        f"policy:{policy.policy_id}:v{policy.version}:allow_cancellation_proposal"
                    ),
                },
                "result": {
                    "policy_id": policy.policy_id,
                    "version": policy.version,
                    "intent": policy.intent,
                    "allow_cancellation_proposal": policy.allow_cancellation_proposal,
                },
            }
        return {
            "call_id": call_id,
            "evidence_refs": {
                "stale_threshold_hours": f"policy:{policy.policy_id}:v{policy.version}:stale_threshold_hours",
            },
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
            "evidence_refs": {
                "fulfillment_status": f"order:{order.order_id}:v{order.version}:fulfillment_status",
                "tracking_ref": f"order:{order.order_id}:v{order.version}:tracking_ref",
            },
            "result": {
                "order_id": order.order_id,
                "version": order.version,
                "reference": order.reference,
                "fulfillment_status": order.fulfillment_status,
                "tracking_ref": order.tracking_ref,
            },
        }

    tracking = get_tracking(args.order_reference, tenant_id, customer_id)
    if tracking is None:
        return {"call_id": call_id, "error": "TRACKING_UNAVAILABLE"}
    return {
        "call_id": call_id,
        "evidence_refs": {
            "status": f"tracking:{tracking.tracking_ref}:{tracking.last_update.isoformat()}:status",
            "last_update": f"tracking:{tracking.tracking_ref}:{tracking.last_update.isoformat()}:last_update",
        },
        "result": {
            "order_reference": order.reference,
            "tracking_ref": tracking.tracking_ref,
            "status": tracking.status,
            "last_update": tracking.last_update.isoformat(),
        },
    }
