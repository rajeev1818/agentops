"""Token accounting for a bounded investigation."""


def _validate_tokens(value: int, name: str) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")


class TokenBudget:
    def __init__(self, max_tokens: int) -> None:
        _validate_tokens(max_tokens, "max_tokens")
        if max_tokens == 0:
            raise ValueError("max_tokens must be positive")
        self.max_tokens = max_tokens
        self.tokens_consumed_so_far = 0
        self.reserved_tokens = 0

    def record_usage(self, input_tokens: int, output_tokens: int) -> None:
        _validate_tokens(input_tokens, "input_tokens")
        _validate_tokens(output_tokens, "output_tokens")
        total = input_tokens + output_tokens
        self.tokens_consumed_so_far += total

    def can_fit(self, input_tokens: int, max_output_tokens: int) -> bool:
        _validate_tokens(input_tokens, "input_tokens")
        _validate_tokens(max_output_tokens, "max_output_tokens")
        return self.tokens_consumed_so_far + input_tokens + max_output_tokens + self.reserved_tokens <= self.max_tokens

    def reserve(self, input_tokens: int, max_output_tokens: int) -> None:
        _validate_tokens(input_tokens, "input_tokens")
        _validate_tokens(max_output_tokens, "max_output_tokens")

        if not self.can_fit(input_tokens, max_output_tokens):
            raise ValueError("token limit exceeded")
        self.reserved_tokens += input_tokens + max_output_tokens

    def reconcile(
    self,
    reserved_amount: int,
    actual_input_tokens: int,
    actual_output_tokens: int,
    ) -> None:
        _validate_tokens(reserved_amount, "reserved_amount")
        _validate_tokens(actual_input_tokens, "actual_input_tokens")
        _validate_tokens(actual_output_tokens, "actual_output_tokens")
        if reserved_amount > self.reserved_tokens:
            raise ValueError("reserved_amount cannot be greater than reserved tokens")
        self.reserved_tokens -= reserved_amount
        self.tokens_consumed_so_far += actual_input_tokens + actual_output_tokens
