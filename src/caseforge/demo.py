"""A scripted stand-in for the model, for demos and tests without an API key.

Only the model's replies are scripted. The loop, tools, test runs, coverage, mutation testing and gate are real.
"""

from collections.abc import Callable

from anthropic.types.beta import BetaMessage

HAPPY_PATH = '''\
from pricing import order_total


def test_sums_price_times_quantity():
    assert order_total([(1000, 2), (4000, 1)]) == 6000


def test_large_order_gets_ten_percent_off():
    assert order_total([(20000, 1)]) == 18000


def test_coupon_takes_five_dollars_off():
    assert order_total([(6000, 1)], "SAVE5") == 5500
'''

FULL_SUITE = '''\
import pytest

from pricing import order_total


def test_sums_price_times_quantity():
    assert order_total([(1000, 2), (4000, 1)]) == 6000


@pytest.mark.parametrize("quantity", [1, 99])
def test_quantity_limits_are_accepted(quantity):
    assert order_total([(60, quantity)]) == 60 * quantity + (799 if quantity == 1 else 0)


@pytest.mark.parametrize("quantity", [-1, 0, 100])
def test_quantity_outside_limits_is_rejected(quantity):
    with pytest.raises(ValueError, match="quantity"):
        order_total([(60, quantity)])


@pytest.mark.parametrize("subtotal, total", [(9999, 9999), (10001, 9001), (20000, 18000)])
def test_discount_around_the_threshold(subtotal, total):
    assert order_total([(subtotal, 1)]) == total


{marker}def test_discount_applies_at_exactly_100_dollars():
    assert order_total([(10000, 1)]) == 9000


def test_coupon_applies_after_the_discount():
    assert order_total([(20000, 1)], "SAVE5") == 17500


def test_coupon_never_makes_the_amount_negative():
    assert order_total([(300, 1)], "SAVE5") == 799


def test_unknown_coupon_is_rejected():
    with pytest.raises(ValueError, match="coupon"):
        order_total([(6000, 1)], "NOPE")


@pytest.mark.parametrize("subtotal, total", [(4999, 5798), (5000, 5000)])
def test_free_shipping_starts_at_50_dollars(subtotal, total):
    assert order_total([(subtotal, 1)]) == total


def test_shipping_is_judged_after_the_coupon():
    assert order_total([(5400, 1)], "SAVE5") == 4900 + 799
'''
XFAIL = '@pytest.mark.xfail(strict=True, reason="BUG REQ-3: no discount at exactly $100.00")\n'
BUG_TEST = "test_discount_applies_at_exactly_100_dollars"
BUG_CODE = XFAIL + f"def {BUG_TEST}():\n    assert order_total([(10000, 1)]) == 9000\n"


def _case(n: int, req: str, title: str, technique: str, priority: str, steps: str, expected: str, test: str) -> dict:
    return {"id": f"TC-{n:02}", "requirement": req, "title": title, "technique": technique, "priority": priority,
            "steps": steps, "expected": expected, "test_name": test}


FIRST_PLAN = [
    _case(1, "REQ-1", "Subtotal of several items", "equivalence", "high",
          "Order 2 x $10.00 and 1 x $40.00", "$60.00", "test_sums_price_times_quantity"),
    _case(2, "REQ-3", "Discount on a large order", "equivalence", "high",
          "Order 1 x $200.00", "$180.00", "test_large_order_gets_ten_percent_off"),
    _case(3, "REQ-4", "Valid coupon", "equivalence", "high",
          "Order 1 x $60.00 with SAVE5", "$55.00", "test_coupon_takes_five_dollars_off"),
]
FULL_PLAN = [
    FIRST_PLAN[0],
    _case(2, "REQ-2", "Smallest and largest quantity", "boundary", "high",
          "Order quantity 1, then 99", "Both accepted", "test_quantity_limits_are_accepted"),
    _case(3, "REQ-2", "Quantity just outside the limits", "negative", "high",
          "Order quantity -1, 0 and 100", "ValueError", "test_quantity_outside_limits_is_rejected"),
    _case(4, "REQ-3", "Discount just below and above $100.00", "boundary", "high",
          "Order $99.99, $100.01 and $200.00", "10% off only above the threshold",
          "test_discount_around_the_threshold"),
    _case(5, "REQ-3", "Discount at exactly $100.00", "boundary", "high", "Order $100.00", "$90.00", BUG_TEST),
    _case(6, "REQ-4", "Coupon with the 10% discount", "decision-table", "medium",
          "Order $200.00 with SAVE5", "$175.00", "test_coupon_applies_after_the_discount"),
    _case(7, "REQ-4", "Coupon worth more than the order", "boundary", "medium",
          "Order $3.00 with SAVE5", "Only shipping, $7.99", "test_coupon_never_makes_the_amount_negative"),
    _case(8, "REQ-4", "Unknown coupon", "negative", "medium",
          "Order $60.00 with NOPE", "ValueError", "test_unknown_coupon_is_rejected"),
    _case(9, "REQ-5", "Free shipping threshold", "boundary", "high",
          "Order $49.99, then $50.00", "$57.98, then $50.00", "test_free_shipping_starts_at_50_dollars"),
    _case(10, "REQ-5", "Coupon drops the order below free shipping", "decision-table", "medium",
          "Order $54.00 with SAVE5", "$49.00 plus $7.99 shipping", "test_shipping_is_judged_after_the_coupon"),
]
BUG = {"requirement": "REQ-3", "summary": "No discount at exactly $100.00: the code uses > instead of >=",
       "expected": "$90.00", "actual": "$100.00", "test_name": BUG_TEST}



def _example(req: str, call: str, working: str, expected: str, outcome: str = "returns", limit: str = "") -> dict:
    return {"requirement": req, "call": call, "working": working, "outcome": outcome, "expected": expected,
            "limit": limit}


AT_LIMIT = _example("REQ-3", "order_total([(10000, 1)])", "10000 is $100.00, so 10% off: 9000. Free shipping.", "9000",
                    limit="100.00")
EXPECTATIONS = [
    _example("REQ-1", "order_total([(1000, 2), (4000, 1)])", "2000 + 4000 = 6000. Free shipping.", "6000"),
    _example("REQ-2", "order_total([(60, 1)])", "1 is allowed. 60 + 799 shipping = 859.", "859", limit="1"),
    _example("REQ-2", "order_total([(60, 99)])", "99 is allowed. 60 * 99 = 5940. Free shipping.", "5940", limit="99"),
    _example("REQ-2", "order_total([(60, 100)])", "100 is above 99", "ValueError", "raises"),
    _example("REQ-3", "order_total([(9999, 1)])", "Below $100.00, no discount. Free shipping.", "9999"),
    AT_LIMIT,
    _example("REQ-4", "order_total([(500, 1)], 'SAVE5')", "500 - 500 = 0. Shipping 799.", "799", limit="0.00"),
    _example("REQ-4", "order_total([(300, 1)], 'SAVE5')", "300 - 500 is below 0, so 0. Shipping 799.", "799"),
    _example("REQ-5", "order_total([(5000, 1)])", "Exactly $50.00, so free shipping.", "5000", limit="50.00"),
]

SCRIPT: list[str | list[tuple[str, dict]]] = [
    [("record_expectations", {"examples": EXPECTATIONS})],
    [("record_expectations", {"examples": [AT_LIMIT]})],
    [("plan_test_cases", {"cases": FIRST_PLAN}), ("write_tests", {"code": HAPPY_PATH}), ("run_test_suite", {})],
    "The happy paths pass. Handing over to the quality gate.",
    [("plan_test_cases", {"cases": FULL_PLAN}), 
     ("edit_tests", {"code": FULL_SUITE.format(marker=""),
                     "remove": "test_large_order_gets_ten_percent_off, test_coupon_takes_five_dollars_off"}),
     ("run_test_suite", {})],
    [("report_bugs", {"bugs": [BUG]}), ("edit_tests", {"code": BUG_CODE}),
     ("run_test_suite", {}), ("run_mutation_test", {})],
    "Every requirement is covered. One bug found: REQ-3 fails at exactly $100.00.",
]


def message(content: str | list[tuple[str, dict]], n: int = 0) -> BetaMessage:
    """Build a real API reply object from text or from a list of tool calls."""
    if isinstance(content, str):
        blocks, stop = [{"type": "text", "text": content}], "end_turn"
    else:
        blocks = [{"type": "tool_use", "id": f"toolu_{n}_{i}", "name": name, "input": args}
                  for i, (name, args) in enumerate(content)]
        stop = "tool_use"
    return BetaMessage.model_validate({
        "id": f"msg_{n}", "type": "message", "role": "assistant", "model": "scripted", "content": blocks,
        "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 0, "output_tokens": 0}})


def scripted_model(script: list = SCRIPT) -> Callable[[list, list], BetaMessage]:
    replies = iter([message(content, n) for n, content in enumerate(script)])
    return lambda messages, tools: next(replies)
