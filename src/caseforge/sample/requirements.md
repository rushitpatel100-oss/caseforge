# Checkout pricing requirements

- REQ-1: The subtotal is the sum of unit price times quantity over all items.
- REQ-2: Quantity must be between 1 and 99 inclusive. Anything else raises ValueError.
- REQ-3: Orders with a subtotal of $100.00 or more get a 10% discount.
- REQ-4: Coupon SAVE5 takes $5.00 off after the discount. The result never goes below $0.00. An unknown coupon raises ValueError.
- REQ-5: Shipping costs $7.99. It is free when the amount after discounts and coupons is $50.00 or more.
