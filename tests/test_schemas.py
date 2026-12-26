import pytest
from pydantic import ValidationError

from agentops.schemas import Classification, Intent


def test_valid_classification() -> None:
    result = Classification(intent="DELIVERY_DELAY", order_reference="ORD-1042")
    assert result.intent == Intent.DELIVERY_DELAY
    assert result.order_reference == "ORD-1042"


def test_unknown_reference_can_be_null() -> None:
    result = Classification(intent="UNKNOWN", order_reference=None)
    assert result.intent == Intent.UNKNOWN
    assert result.order_reference is None


@pytest.mark.parametrize(
    ("payload", "error_type"),
    [
        ({"intent": "REFUND_NOW", "order_reference": None}, "enum"),
        ({"intent": "UNKNOWN", "order_reference": None, "tenant_id": "tenant-b"}, "extra_forbidden"),
        ({"intent": "UNKNOWN"}, "missing"),
        ({"intent": "UNKNOWN", "order_reference": 123}, "string_type"),
    ],
)
def test_invalid_classification_is_rejected(payload: dict, error_type: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Classification.model_validate(payload)
    assert exc_info.value.errors()[0]["type"] == error_type
