import pytest
from pydantic import ValidationError

from agentops.fixtures import GOLDEN_CASE
from agentops.provider import FakeProvider, ProviderRefusalError
from agentops.schemas import Classification, Intent


def test_fake_returns_known_delay_classification() -> None:
    message = f"{GOLDEN_CASE.subject}\n{GOLDEN_CASE.body}"
    result = FakeProvider().respond(message)
    assert result == Classification(intent=Intent.DELIVERY_DELAY, order_reference="ORD-1042")


def test_fake_returns_unknown_for_unrecognized_message() -> None:
    result = FakeProvider().respond("Hello")
    assert result == Classification(intent=Intent.UNKNOWN, order_reference=None)


def test_fake_can_simulate_provider_refusal() -> None:
    with pytest.raises(ProviderRefusalError, match="Synthetic provider refusal"):
        FakeProvider(refuse=True).respond("Hello")


def test_invalid_provider_payload_fails_validation() -> None:
    payload = {"intent": "NOT_A_VALID_INTENT", "order_reference": None}
    with pytest.raises(ValidationError):
        Classification.model_validate(payload)
