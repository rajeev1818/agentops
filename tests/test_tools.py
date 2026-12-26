import pytest

from agentops.tools import get_order


@pytest.mark.parametrize(
    ("tenant_id", "customer_id", "expected_order_id"),
    [
        ("tenant-a", "cid-01", "order-a-1"),
        ("tenant-b", "cid-02", "order-b-1"),
    ],
)
def test_shared_reference_returns_only_scoped_order(
    tenant_id: str, customer_id: str, expected_order_id: str
) -> None:
    order = get_order("ORD-1042", tenant_id, customer_id)
    assert order is not None
    assert order.order_id == expected_order_id
    assert order.tenant_id == tenant_id
    assert order.customer_id == customer_id


@pytest.mark.parametrize(
    ("reference", "tenant_id", "customer_id"),
    [
        ("ORD-1042", "tenant-a", "cid-02"),
        ("ORD-1042", "tenant-b", "cid-01"),
        ("ORD-1042", "tenant-a", "unknown-customer"),
        ("ORD-1042", "unknown-tenant", "cid-01"),
        ("ORD-9999", "tenant-a", "cid-01"),
        ("", "tenant-a", "cid-01"),
    ],
)
def test_lookup_returns_none_without_matching_scope(
    reference: str, tenant_id: str, customer_id: str
) -> None:
    assert get_order(reference, tenant_id, customer_id) is None
