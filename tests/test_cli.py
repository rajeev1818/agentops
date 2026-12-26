import json
from unittest.mock import patch

from agentops import main
from agentops.agent_loop import InvestigationError


def test_cli_prints_golden_recommendation(capsys) -> None:
    main()
    output = capsys.readouterr().out
    assert "Provider: scripted fake" in output
    result = json.loads(output[output.index("{"):])
    assert result["intent"] == "DELIVERY_DELAY"
    assert result["order_reference"] == "ORD-1042"
    assert result["recommended_action"] == "SUPPORT_ESCALATION"
    assert result["disposition"] == "READY_FOR_REVIEW"


def test_cli_handles_investigation_failure(capsys) -> None:
    with patch("agentops.agent_loop.investigate", side_effect=InvestigationError("PROVIDER_ERROR")):
        main()
    assert "Human review required: PROVIDER_ERROR" in capsys.readouterr().out
