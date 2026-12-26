import pytest
from pydantic import ValidationError

from agentops.schemas import GetOrderArgs


def test_valid_order_reference() -> None:
    args = GetOrderArgs.model_validate({"order_reference": "ORD-1042"})
    assert args.order_reference == "ORD-1042"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"order_reference": ""},
        {"order_reference": "x" * 65},
        {"order_reference": 1042},
        {"order_reference": "ORD-1042", "tenant_id": "tenant-b"},
        {"order_reference": "ORD-1042", "customer_id": "cid-02"},
    ],
)
def test_invalid_or_extra_arguments_are_rejected(payload: dict) -> None:
    with pytest.raises(ValidationError):
        GetOrderArgs.model_validate(payload)
