import pytest

from agentops.token_budget import TokenBudget


def test_initial_budget_and_recorded_usage() -> None:
    budget = TokenBudget(max_tokens=5000)
    assert budget.tokens_consumed_so_far == 0
    budget.record_usage(input_tokens=800, output_tokens=200)
    assert budget.max_tokens - budget.tokens_consumed_so_far == 4000


def test_multiple_calls_accumulate_usage() -> None:
    budget = TokenBudget(max_tokens=1000)
    budget.record_usage(input_tokens=200, output_tokens=100)
    budget.record_usage(input_tokens=400, output_tokens=300)
    assert budget.tokens_consumed_so_far == 1000


@pytest.mark.parametrize("input_tokens,output_tokens", [(-1, 0), (0, -1)])
def test_negative_usage_is_rejected_without_changing_budget(input_tokens, output_tokens) -> None:
    budget = TokenBudget(max_tokens=100)
    with pytest.raises(ValueError):
        budget.record_usage(input_tokens=input_tokens, output_tokens=output_tokens)
    assert budget.tokens_consumed_so_far == 0


def test_usage_over_budget_is_recorded_and_blocks_more_calls() -> None:
    budget = TokenBudget(max_tokens=100)
    budget.record_usage(input_tokens=60, output_tokens=20)
    budget.record_usage(input_tokens=15, output_tokens=6)
    assert budget.tokens_consumed_so_far == 101
    assert not budget.can_fit(input_tokens=0, max_output_tokens=1)


@pytest.mark.parametrize("maximum", [0, -1])
def test_invalid_maximum_is_rejected(maximum) -> None:
    with pytest.raises(ValueError):
        TokenBudget(max_tokens=maximum)


def test_unknown_usage_is_not_silently_recorded_as_zero() -> None:
    budget = TokenBudget(max_tokens=100)
    with pytest.raises(ValueError):
        budget.record_usage(input_tokens=None, output_tokens=None)
    assert budget.tokens_consumed_so_far == 0


def test_request_must_fit_remaining_budget() -> None:
    budget = TokenBudget(max_tokens=1000)
    budget.record_usage(input_tokens=100, output_tokens=100)
    assert budget.can_fit(input_tokens=500, max_output_tokens=300)
    assert not budget.can_fit(input_tokens=500, max_output_tokens=301)
    assert budget.tokens_consumed_so_far == 200


@pytest.mark.parametrize(
    "input_tokens,max_output_tokens", [(-1, 0), (0, -1)]
)
def test_request_estimates_cannot_be_negative(input_tokens, max_output_tokens) -> None:
    budget = TokenBudget(max_tokens=100)
    with pytest.raises(ValueError):
        budget.can_fit(input_tokens=input_tokens, max_output_tokens=max_output_tokens)


@pytest.mark.parametrize("value", [None, True, False, 1.5, float("nan"), float("inf"), "10"])
def test_non_integer_token_counts_are_rejected(value) -> None:
    with pytest.raises(ValueError):
        TokenBudget(max_tokens=value)

    budget = TokenBudget(max_tokens=100)
    for input_tokens, output_tokens in [(value, 0), (0, value)]:
        with pytest.raises(ValueError):
            budget.record_usage(input_tokens, output_tokens)
        with pytest.raises(ValueError):
            budget.can_fit(input_tokens, output_tokens)
    assert budget.tokens_consumed_so_far == 0


def test_usage_must_be_supplied_explicitly() -> None:
    budget = TokenBudget(max_tokens=100)
    with pytest.raises(TypeError):
        budget.record_usage()


def test_reservations_accumulate_and_exact_fit_is_allowed() -> None:
    budget = TokenBudget(max_tokens=100)
    budget.reserve(input_tokens=20, max_output_tokens=30)
    assert budget.reserved_tokens == 50
    assert budget.tokens_consumed_so_far == 0
    assert budget.can_fit(input_tokens=20, max_output_tokens=30)
    budget.reserve(input_tokens=20, max_output_tokens=30)
    assert budget.reserved_tokens == 100
    assert not budget.can_fit(input_tokens=0, max_output_tokens=1)


def test_failed_reservation_leaves_budget_unchanged() -> None:
    budget = TokenBudget(max_tokens=100)
    budget.reserve(input_tokens=20, max_output_tokens=30)
    with pytest.raises(ValueError):
        budget.reserve(input_tokens=20, max_output_tokens=31)
    assert budget.reserved_tokens == 50


@pytest.mark.parametrize("value", [-1, None, True, 1.5, float("nan"), float("inf")])
def test_invalid_reservation_leaves_budget_unchanged(value) -> None:
    budget = TokenBudget(max_tokens=100)
    for input_tokens, output_tokens in [(value, 0), (0, value)]:
        with pytest.raises(ValueError):
            budget.reserve(input_tokens, output_tokens)
    assert budget.reserved_tokens == 0


def test_reconciliation_releases_unused_capacity() -> None:
    budget = TokenBudget(1000)
    budget.reserve(input_tokens=700, max_output_tokens=300)
    budget.reconcile(reserved_amount=1000, actual_input_tokens=700, actual_output_tokens=100)
    assert budget.reserved_tokens == 0
    assert budget.tokens_consumed_so_far == 800
    assert budget.can_fit(input_tokens=100, max_output_tokens=100)


def test_reconciliation_cannot_release_more_than_reserved() -> None:
    budget = TokenBudget(100)
    budget.reserve(input_tokens=20, max_output_tokens=30)
    with pytest.raises(ValueError):
        budget.reconcile(reserved_amount=51, actual_input_tokens=20, actual_output_tokens=10)
    assert (budget.reserved_tokens, budget.tokens_consumed_so_far) == (50, 0)


@pytest.mark.parametrize("value", [-1, None, True, 1.5, float("nan")])
@pytest.mark.parametrize("field", ["reserved_amount", "actual_input_tokens", "actual_output_tokens"])
def test_invalid_reconciliation_leaves_counters_unchanged(value, field) -> None:
    budget = TokenBudget(100)
    budget.reserve(input_tokens=20, max_output_tokens=30)
    args = dict(reserved_amount=50, actual_input_tokens=20, actual_output_tokens=10)
    args[field] = value
    with pytest.raises(ValueError):
        budget.reconcile(**args)
    assert (budget.reserved_tokens, budget.tokens_consumed_so_far) == (50, 0)


def test_actual_overrun_is_recorded() -> None:
    budget = TokenBudget(100)
    budget.reserve(input_tokens=60, max_output_tokens=40)
    budget.reconcile(reserved_amount=100, actual_input_tokens=70, actual_output_tokens=45)
    assert (budget.reserved_tokens, budget.tokens_consumed_so_far) == (0, 115)
    assert not budget.can_fit(input_tokens=0, max_output_tokens=1)


def test_unreconciled_request_keeps_reservation() -> None:
    budget = TokenBudget(100)
    budget.reserve(input_tokens=60, max_output_tokens=40)
    assert not budget.can_fit(input_tokens=1, max_output_tokens=0)
