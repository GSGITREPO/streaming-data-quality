"""Tests for RuleSet validation, results, and batch summaries."""

import json

import pytest

from dq import (
    RuleSet,
    NotNull,
    OfType,
    InRange,
    InSet,
    MatchesRegex,
    Severity,
)


def make_order_ruleset() -> RuleSet:
    return RuleSet([
        NotNull("order_id"),
        MatchesRegex("order_id", r"^ORD-\d{6}$"),
        NotNull("customer_id"),
        OfType("quantity", int, strict_int=True),
        InRange("quantity", minimum=1, maximum=10_000),
        InSet("currency", {"USD", "EUR", "GBP"}),
        # A price of exactly 0 is suspicious but not fatal -> WARN, min above 0.
        InRange("unit_price", minimum=0.01, severity=Severity.WARN),
    ])


def test_empty_ruleset_rejected():
    with pytest.raises(ValueError):
        RuleSet([])


def test_valid_record_passes():
    rs = make_order_ruleset()
    record = {
        "order_id": "ORD-000123",
        "customer_id": "C-9",
        "quantity": 3,
        "currency": "USD",
        "unit_price": 19.99,
    }
    result = rs.validate(record)
    assert result.is_valid
    assert result.violations == []


def test_collects_all_violations_not_just_first():
    rs = make_order_ruleset()
    record = {
        "order_id": "BAD",        # fails regex
        # customer_id missing      -> NotNull fails
        "quantity": 0,             # below min
        "currency": "JPY",         # not in set
        "unit_price": 5.0,
    }
    result = rs.validate(record)
    assert not result.is_valid
    # regex + customer NotNull + quantity range + currency set = 4 errors
    assert len(result.errors) == 4


def test_warning_does_not_invalidate_record():
    rs = make_order_ruleset()
    record = {
        "order_id": "ORD-000999",
        "customer_id": "C-1",
        "quantity": 1,
        "currency": "EUR",
        "unit_price": 0,           # WARN only
    }
    result = rs.validate(record)
    assert result.is_valid          # still valid despite the warning
    assert result.has_warnings
    assert len(result.warnings) == 1


def test_result_serializes_to_json():
    rs = make_order_ruleset()
    result = rs.validate({"order_id": "nope", "currency": "USD", "quantity": 1,
                          "customer_id": "C-1", "unit_price": 1.0})
    payload = json.dumps(result.to_dict())  # must not raise
    restored = json.loads(payload)
    assert restored["is_valid"] is False
    assert isinstance(restored["violations"], list)


def test_batch_summary_counts_and_pass_rate():
    rs = make_order_ruleset()
    good = {"order_id": "ORD-000001", "customer_id": "C-1", "quantity": 2,
            "currency": "USD", "unit_price": 9.99}
    bad = {"order_id": "X", "customer_id": "C-2", "quantity": 0,
           "currency": "JPY", "unit_price": 1.0}
    summary = rs.validate_batch([good, good, bad])
    assert summary.passed == 2
    assert summary.failed == 1
    assert summary.total == 3
    assert summary.pass_rate == pytest.approx(2 / 3, rel=1e-6)


def test_batch_summary_ranks_failing_rules():
    rs = make_order_ruleset()
    bad = {"order_id": "X", "customer_id": "C", "quantity": 0,
           "currency": "JPY", "unit_price": 1.0}
    summary = rs.validate_batch([bad, bad, bad])
    counts = summary.violation_counts_by_rule()
    # Each bad record fires regex, in_range, in_set every time.
    assert counts["matches_regex"] == 3
    assert counts["in_range"] == 3
    assert counts["in_set"] == 3
    # Dict is ordered by frequency descending.
    assert list(counts.values()) == sorted(counts.values(), reverse=True)
