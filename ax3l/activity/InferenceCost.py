"""Ax3l's Standard short-context text estimate for cumulative token counts."""


def text_cost(model, inputs, outputs, cached, writes) -> int | None:
    """Tenths of a microdollar. Unclassified input uses the 30-minute write rate."""
    if model != "gpt-6.3-astra" or None in (inputs, outputs, cached):
        return None
    if writes is None:
        writes = inputs - cached
    fresh = inputs - cached - writes
    if min(cached, writes, fresh, outputs) < 0:
        raise ValueError("Inconsistent token breakdown")
    # Cached and reasoning tokens are already included in input and output.
    return 80 * fresh + 4 * cached + 100 * writes + 400 * outputs


def usd(cost: int) -> float:
    return cost / 10_000_000
