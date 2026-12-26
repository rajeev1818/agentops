"""Minimal provider seam for offline tests."""

from typing import Protocol

from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Classification, Intent


class ProviderError(Exception):
    """Base class for provider failures."""


class ProviderRefusalError(ProviderError):
    """The provider declined to produce a classification."""


class ProviderOutputError(ProviderError):
    """The provider returned an incomplete or invalid classification."""


class ProviderRequestError(ProviderError):
    """The provider request failed."""


class Provider(Protocol):
    def respond(self, message: str) -> Classification: ...


class FakeProvider:
    def __init__(self, *, refuse: bool = False) -> None:
        self.refuse = refuse

    def respond(self, message: str) -> Classification:
        if self.refuse:
            raise ProviderRefusalError("Synthetic provider refusal")
        if message == f"{GOLDEN_CASE.subject}\n{GOLDEN_CASE.body}":
            return Classification(intent=Intent.DELIVERY_DELAY, order_reference="ORD-1042")
        return Classification(intent=Intent.UNKNOWN, order_reference=None)

