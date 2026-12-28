"""Offline comparison of abstention and the scripted tool-enabled slice."""
import asyncio
from dataclasses import replace
from datetime import timedelta

from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE, TRACKING
from agentops.schemas import FindingCode


def main() -> None:
    # Expected disposition and stale finding, independently labelled.
    cases = [
        ("golden", GOLDEN_CASE, "READY_FOR_REVIEW", True),
        ("late-wording", replace(GOLDEN_CASE, body="ORD-1042 is late."), "READY_FOR_REVIEW", True),
        ("check-wording", replace(GOLDEN_CASE, body="Please check ORD-1042."), "READY_FOR_REVIEW", True),
        ("71-hours", replace(GOLDEN_CASE, clock=TRACKING[0].last_update + timedelta(hours=71)),
         "ESCALATE", False),
        ("72-hours", replace(GOLDEN_CASE, clock=TRACKING[0].last_update + timedelta(hours=72)),
         "READY_FOR_REVIEW", True),
        ("unknown-sender", replace(GOLDEN_CASE, verified_sender="unknown@test.invalid"),
         "ESCALATE", None),
    ]
    direct_correct = tool_correct = 0
    print("Offline scripted comparison | case / expected / direct / tools")
    for name, case, expected, expected_stale in cases:
        # The direct baseline has no current tracking or policy data.
        direct = ("ESCALATE", None)
        try:
            result = asyncio.run(investigate(case, ScriptedAgent(case.clock)))
            stale = next((f.value for f in result.findings if f.code == FindingCode.TRACKING_STALE), None)
            tools = (result.disposition.value, stale)
        except InvestigationError:
            tools = ("ESCALATE", None)
        expected_result = (expected, expected_stale)
        direct_correct += direct == expected_result
        tool_correct += tools == expected_result
        print(name, expected_result, direct, tools)
    print(f"Disposition + finding: direct {direct_correct}/{len(cases)}, tools {tool_correct}/{len(cases)}")
    print("One synthetic family, scripted providers, no live model accuracy measured.")


if __name__ == "__main__":
    main()
