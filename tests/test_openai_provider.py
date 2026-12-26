"""Adapter tests using an injected client. No network or API key required."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

openai = pytest.importorskip("openai")

from agentops.openai_provider import OpenAIProvider
from agentops.provider import ProviderOutputError, ProviderRefusalError, ProviderRequestError
from agentops.schemas import Classification, Intent


def make_provider(response=None, error=None):
    client = Mock()
    client.with_options.return_value = client
    if error is not None:
        client.responses.parse.side_effect = error
    else:
        client.responses.parse.return_value = response
    return OpenAIProvider(client, model="test-model"), client


def test_parses_classification() -> None:
    expected = Classification(intent=Intent.DELIVERY_DELAY, order_reference="ORD-1042")
    response = SimpleNamespace(status="completed", output=[], output_parsed=expected)
    provider, client = make_provider(response)
    assert provider.respond("ORD-1042 is late") == expected
    client.with_options.assert_called_once_with(max_retries=0, timeout=10.0)
    assert client.responses.parse.call_args.kwargs["text_format"] is Classification
    assert client.responses.parse.call_args.kwargs["store"] is False


def test_refusal_is_distinct() -> None:
    message = SimpleNamespace(type="message", content=[SimpleNamespace(type="refusal")])
    provider, _ = make_provider(SimpleNamespace(status="completed", output=[message], output_parsed=None))
    with pytest.raises(ProviderRefusalError):
        provider.respond("Hello")


@pytest.mark.parametrize("status", ["completed", "incomplete", "failed"])
def test_missing_or_incomplete_output_is_rejected(status: str) -> None:
    provider, _ = make_provider(SimpleNamespace(status=status, output=[], output_parsed=None))
    with pytest.raises(ProviderOutputError):
        provider.respond("Hello")


def test_api_error_is_translated() -> None:
    provider, _ = make_provider(error=openai.OpenAIError("internal details"))
    with pytest.raises(ProviderRequestError, match="Classification request failed"):
        provider.respond("Hello")


def test_invalid_parsed_output_is_translated() -> None:
    provider, _ = make_provider(error=ValueError("invalid JSON"))
    with pytest.raises(ProviderOutputError):
        provider.respond("Hello")


def test_invented_reference_is_rejected() -> None:
    result = Classification(intent=Intent.ORDER_STATUS, order_reference="ORD-9999")
    provider, _ = make_provider(SimpleNamespace(status="completed", output=[], output_parsed=result))
    with pytest.raises(ProviderOutputError, match="not present"):
        provider.respond("Where is ORD-1042?")
