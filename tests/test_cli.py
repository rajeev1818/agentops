import json
from unittest.mock import patch

from agentops import main
from agentops.provider import FakeProvider


def test_cli_prints_golden_classification(capsys) -> None:
    main()
    output = capsys.readouterr().out
    assert json.loads(output) == {
        "intent": "DELIVERY_DELAY",
        "order_reference": "ORD-1042",
    }


def test_cli_handles_provider_refusal(capsys) -> None:
    with patch("agentops.FakeProvider", return_value=FakeProvider(refuse=True)):
        main()
    output = capsys.readouterr().out
    assert output.strip() == "Classification unavailable. Please request human review."
    assert "Synthetic provider refusal" not in output
