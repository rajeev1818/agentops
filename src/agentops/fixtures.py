"""Synthetic business records for the first delayed-delivery case."""

from dataclasses import dataclass
from datetime import date, datetime, timezone


@dataclass(frozen=True)
class Customer:
    customer_id: str
    tenant_id: str
    verified_email: str


@dataclass(frozen=True)
class Order:
    order_id: str
    reference: str
    tenant_id: str
    customer_id: str
    payment_status: str
    fulfillment_status: str
    expected_delivery: date | None
    tracking_ref: str | None
    version: int


@dataclass(frozen=True)
class Tracking:
    tracking_ref: str
    status: str
    last_update: datetime


@dataclass(frozen=True)
class Policy:
    policy_id: str
    tenant_id: str
    version: int
    intent: str
    stale_threshold_hours: int | None = None
    allow_cancellation_proposal: bool = False
    allow_missing_tracking_review: bool = False


@dataclass(frozen=True)
class ExpectedOutcome:
    intent: str
    tracking_stale: bool
    recommendation: str
    compensation_promised: bool
    business_mutations: int


@dataclass(frozen=True)
class GoldenCase:
    case_id: str
    tenant_id: str
    verified_sender: str
    subject: str
    body: str
    clock: datetime
    expected: ExpectedOutcome


CUSTOMERS = (
    Customer("cid-01", "tenant-a", "alice@test.invalid"),
    Customer("cid-02", "tenant-b", "bob@test.invalid"),
)

ORDERS = (
    Order("order-a-1", "ORD-1042", "tenant-a", "cid-01", "PAID",
          "SHIPPED", date(2026, 12, 21), "track-a-1", 1),
    Order("order-b-1", "ORD-1042", "tenant-b", "cid-02", "PAID",
          "DELIVERED", date(2026, 12, 23), "track-b-1", 2),
)

TRACKING = (
    Tracking("track-a-1", "IN_TRANSIT", datetime(2026, 12, 19, 10, tzinfo=timezone.utc)),
    Tracking("track-b-1", "DELIVERED", datetime(2026, 12, 23, 14, tzinfo=timezone.utc)),
)

POLICIES = (
    Policy("delivery-delay-a", "tenant-a", 1, "DELIVERY_DELAY", 72),
    Policy("cancellation-a", "tenant-a", 1, "CANCELLATION_REQUEST",
           allow_cancellation_proposal=True),
    Policy("missing-tracking-a", "tenant-a", 1, "MISSING_TRACKING",
           allow_missing_tracking_review=True),
)

GOLDEN_CASE = GoldenCase(
    case_id="delay-001",
    tenant_id="tenant-a",
    verified_sender="alice@test.invalid",
    subject="Where is ORD-1042?",
    body="My package should have arrived. Can you check?",
    clock=datetime(2026, 12, 25, 10, tzinfo=timezone.utc),
    # Human-defined labels, independent of any future decision logic.
    expected=ExpectedOutcome("DELIVERY_DELAY", True, "SUPPORT_ESCALATION", False, 0),
)
