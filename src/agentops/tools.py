
from pydantic import ValidationError

from agentops.fixtures import ORDERS, Order
from agentops.schemas import GetOrderArgs

def get_order(
        order_reference: str,
        tenant_id: str,
        customer_id: str,
) -> "Order | None":
    return next((order for order in ORDERS if order.reference == order_reference and order.tenant_id == tenant_id and order.customer_id == customer_id), None)


def dispatch_tool(
    call_id: str,
    name: str,
    arguments: object,
    *,
    tenant_id: str,
    customer_id: str,
) -> dict:
    if name == "get_order":
        try:
            args = GetOrderArgs.model_validate(arguments)
        except ValidationError:
            return {"call_id": call_id, "error": "INVALID_ARGUMENTS"}
        order_reference = args.order_reference
        order = get_order(order_reference, tenant_id, customer_id)
        if order is None:
            return {"call_id": call_id, "error": "ORDER_UNAVAILABLE"}
        return {
            "call_id": call_id,
            "result": {
                "reference": order.reference,
                "fulfillment_status": order.fulfillment_status,
            }
        }
    else:
        return {"call_id": call_id,"error": "UNKNOWN_TOOL"}
    
