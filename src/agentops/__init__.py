"""AgentOps synthetic support operations project."""
from agentops.provider import FakeProvider, ProviderRefusalError

def main() -> None:
    from agentops.fixtures import GOLDEN_CASE
    provider = FakeProvider()

    try:
        classification = provider.respond(f"{GOLDEN_CASE.subject}\n{GOLDEN_CASE.body}")
    except ProviderRefusalError:
        print("Classification unavailable. Please request human review.")
        return

    print(classification.model_dump_json(indent=2))
