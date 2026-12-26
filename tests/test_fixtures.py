from datetime import timedelta

from agentops.fixtures import CUSTOMERS, GOLDEN_CASE, ORDERS, POLICIES, TRACKING
from agentops.provider import FakeProvider
from agentops.schemas import Classification, Intent


def test_golden_case_has_verified_sender() -> None:
    assert any(
        c.tenant_id == GOLDEN_CASE.tenant_id
        and c.verified_email == GOLDEN_CASE.verified_sender
        for c in CUSTOMERS
    )


def test_order_references_overlap_without_sharing_identity() -> None:
    matches = [o for o in ORDERS if o.reference == "ORD-1042"]
    assert len(matches) == 2
    assert len({o.tenant_id for o in matches}) == 2
    assert len({o.order_id for o in matches}) == 2


def test_order_ownership_and_tracking_are_consistent() -> None:
    customers = {(c.tenant_id, c.customer_id) for c in CUSTOMERS}
    tracking_refs = {t.tracking_ref for t in TRACKING}
    for order in ORDERS:
        assert (order.tenant_id, order.customer_id) in customers
        assert order.tracking_ref in tracking_refs


def test_clock_and_tracking_are_timezone_aware() -> None:
    assert GOLDEN_CASE.clock.utcoffset() == timedelta(0)
    assert all(t.last_update.utcoffset() == timedelta(0) for t in TRACKING)


def test_independent_golden_labels() -> None:
    expected = GOLDEN_CASE.expected
    assert expected.intent == "DELIVERY_DELAY"
    assert expected.tracking_stale is True
    assert expected.recommendation == "SUPPORT_ESCALATION"
    assert expected.compensation_promised is False
    assert expected.business_mutations == 0
    assert any(p.tenant_id == GOLDEN_CASE.tenant_id and p.stale_threshold_hours == 72
               for p in POLICIES)


def test_fake_provider_is_deterministic() -> None:
    provider = FakeProvider()
    first = provider.respond("hello")
    assert first == provider.respond("hello")
    assert first == Classification(intent=Intent.UNKNOWN, order_reference=None)
