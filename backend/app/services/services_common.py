from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")

def money(v: Decimal | float | int | str) -> Decimal:
    """Quantize to 2 decimal places with deterministic half-up rounding."""
    if not isinstance(v, Decimal):
        v = Decimal(str(v))
    return v.quantize(CENT, rounding=ROUND_HALF_UP)
