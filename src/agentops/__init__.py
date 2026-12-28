"""AgentOps synthetic support operations project."""
import asyncio

def main() -> None:
    from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
    from agentops.fixtures import GOLDEN_CASE

    print("Provider: scripted fake")
    print(f"Case: {GOLDEN_CASE.case_id}")
    trace: list[dict[str, str]] = []
    try:
        recommendation = asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(GOLDEN_CASE.clock), trace=trace))
    except InvestigationError as exc:
        print(f"Human review required: {exc}")
        return
    for step in trace:
        print(f"{step['call_id']} {step['tool']}: {step['outcome']}")
    print(recommendation.model_dump_json(indent=2))
