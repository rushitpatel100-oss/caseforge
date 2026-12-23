"""Checkout pricing. All amounts are integer cents."""

COUPONS = {"SAVE5": 500}


def order_total(items: list[tuple[int, int]], coupon: str | None = None) -> int:
    """Return what the customer pays for (unit_price, quantity) items."""
    subtotal = 0
    for price, quantity in items:
        if quantity < 1 or quantity > 99:
            raise ValueError("quantity must be between 1 and 99")
        subtotal += price * quantity

    if subtotal > 10_000:
        subtotal -= subtotal // 10

    if coupon is not None:
        if coupon not in COUPONS:
            raise ValueError("unknown coupon")
        subtotal = max(0, subtotal - COUPONS[coupon])

    shipping = 0 if subtotal >= 5_000 else 799
    return subtotal + shipping
