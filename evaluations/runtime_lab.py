"""Small offline E02/E03 exercises using synthetic inputs."""

import asyncio
import json

from pydantic import ValidationError

from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Classification, Intent


def main() -> None:
    print("E02 | case / JSON parses / schema valid / intent correct")
    samples = [
        ("correct", '{"intent":"DELIVERY_DELAY","order_reference":"ORD-1042"}'),
        ("malformed", '{"intent":'),
        ("invalid-enum", '{"intent":"REFUND","order_reference":null}'),
        ("wrong-intent", '{"intent":"ORDER_STATUS","order_reference":"ORD-1042"}'),
    ]
    for name, raw in samples:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            print(name, False, False, False)
            continue
        try:
            parsed = Classification.model_validate(data)
        except ValidationError:
            print(name, True, False, False)
            continue
        print(name, True, True, parsed.intent == Intent.DELIVERY_DELAY)

    print("E03 | maximum turns / outcome")
    for turns in (1, 4):
        try:
            result = asyncio.run(investigate(
                GOLDEN_CASE, ScriptedAgent(), max_turns=turns
            ))
            outcome = result.disposition.value
        except InvestigationError as exc:
            outcome = str(exc)
        print(turns, outcome)
    print("Synthetic examples only. No live model or accuracy benchmark.")


if __name__ == "__main__":
    main()
