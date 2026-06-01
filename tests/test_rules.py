"""Unit tests for individual rules."""

from dq import (
    NotNull,
    OfType,
    InRange,
    InSet,
    MatchesRegex,
    MaxLength,
    Custom,
    Severity,
)


def test_not_null_missing_field():
    rule = NotNull("order_id")
    v = rule.check({})
    assert v is not None
    assert "missing" in v.message


def test_not_null_none_value():
    rule = NotNull("order_id")
    v = rule.check({"order_id": None})
    assert v is not None
    assert "null" in v.message


def test_not_null_passes():
    rule = NotNull("order_id")
    assert rule.check({"order_id": "ORD-1"}) is None


def test_of_type_passes_for_correct_type():
    assert OfType("quantity", int).check({"quantity": 5}) is None


def test_of_type_fails_for_wrong_type():
    v = OfType("quantity", int).check({"quantity": "5"})
    assert v is not None
    assert "expected int" in v.message


def test_of_type_strict_int_rejects_bool():
    v = OfType("quantity", int, strict_int=True).check({"quantity": True})
    assert v is not None
    assert "bool" in v.message


def test_of_type_ignores_missing_value():
    # OfType does not own presence — NotNull does.
    assert OfType("quantity", int).check({}) is None


def test_in_range_within_bounds():
    assert InRange("q", minimum=1, maximum=10).check({"q": 5}) is None


def test_in_range_below_min():
    v = InRange("q", minimum=1).check({"q": 0})
    assert v is not None and "< min" in v.message


def test_in_range_above_max():
    v = InRange("q", maximum=10).check({"q": 11})
    assert v is not None and "> max" in v.message


def test_in_range_non_numeric():
    v = InRange("q", minimum=0).check({"q": "x"})
    assert v is not None and "not numeric" in v.message


def test_in_set_pass_and_fail():
    rule = InSet("currency", {"USD", "EUR"})
    assert rule.check({"currency": "USD"}) is None
    assert rule.check({"currency": "JPY"}) is not None


def test_matches_regex():
    rule = MatchesRegex("order_id", r"^ORD-\d{6}$")
    assert rule.check({"order_id": "ORD-000123"}) is None
    assert rule.check({"order_id": "ORD-12"}) is not None
    assert rule.check({"order_id": 123}) is not None  # not a string


def test_max_length():
    rule = MaxLength("name", 5)
    assert rule.check({"name": "abc"}) is None
    assert rule.check({"name": "abcdef"}) is not None


def test_custom_field_predicate():
    rule = Custom(lambda v: v > 0, field="price", message="price must be positive")
    assert rule.check({"price": 1}) is None
    assert rule.check({"price": -1}) is not None


def test_custom_cross_field_predicate():
    rule = Custom(
        lambda rec: rec["end"] >= rec["start"],
        message="end must be >= start",
        name="date_order",
    )
    assert rule.check({"start": 1, "end": 2}) is None
    bad = rule.check({"start": 5, "end": 2})
    assert bad is not None and bad.rule_name == "date_order"


def test_custom_predicate_that_raises_is_a_violation_not_a_crash():
    rule = Custom(lambda v: v.nonexistent_attr, field="x", message="boom")
    v = rule.check({"x": 3})
    assert v is not None
    assert "raised" in v.message


def test_warn_severity_carried_through():
    rule = InRange("price", minimum=0.01, severity=Severity.WARN)
    v = rule.check({"price": 0})
    assert v is not None
    assert v.severity is Severity.WARN
