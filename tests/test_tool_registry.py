import pytest

from agentops.schemas import GetOrderArgs, GetPolicyArgs, Intent
from agentops.tool_registry import registry


@pytest.mark.parametrize(
    ("name", "schema", "intents"),
    [
        ("get_order", GetOrderArgs, {"DELIVERY_DELAY", "ORDER_STATUS", "MISSING_TRACKING", "CANCELLATION_REQUEST"}),
        ("get_tracking", GetOrderArgs, {"DELIVERY_DELAY", "MISSING_TRACKING"}),
        ("get_policy", GetPolicyArgs, {"DELIVERY_DELAY", "CANCELLATION_REQUEST", "MISSING_TRACKING"}),
    ],
)
def test_registered_tool_metadata(name: str, schema: type, intents: set[str]) -> None:
    spec = registry.get(name)
    assert spec is not None
    assert spec.name == name
    assert spec.version == "1.0"
    assert spec.arguments_schema is schema
    assert set(spec.allowed_intents) == intents
    assert all(Intent(intent) in Intent for intent in spec.allowed_intents)


@pytest.mark.parametrize("name", ["delete_order", "issue_refund", "unknown", ""])
def test_unregistered_tools_have_no_definition(name: str) -> None:
    assert registry.get(name) is None


def test_registry_keys_match_spec_names() -> None:
    assert set(registry) == {"get_order", "get_tracking", "get_policy"}
    assert all(name == spec.name for name, spec in registry.items())
