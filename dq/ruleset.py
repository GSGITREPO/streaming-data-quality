"""RuleSet — an ordered collection of rules applied to a record or a batch."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from .result import BatchSummary, ValidationResult
from .rules import Rule


class RuleSet:
    """Apply a sequence of rules to records.

    Rules run in order; every rule runs (we collect ALL violations rather than
    short-circuiting) so a dead-letter payload can report everything wrong with
    a record at once.
    """

    def __init__(self, rules: Sequence[Rule]):
        if not rules:
            raise ValueError("RuleSet requires at least one rule")
        self._rules = list(rules)

    def validate(self, record: dict[str, Any]) -> ValidationResult:
        result = ValidationResult()
        for rule in self._rules:
            violation = rule.check(record)
            if violation is not None:
                result.violations.append(violation)
        return result

    def validate_batch(self, records: Iterable[dict[str, Any]]) -> BatchSummary:
        summary = BatchSummary()
        for record in records:
            result = self.validate(record)
            if result.is_valid:
                summary.passed += 1
            else:
                summary.failed += 1
            # Count every violation (errors and warns) for the dashboard view.
            for violation in result.violations:
                summary.record_violation(violation.rule_name)
        return summary

    def __len__(self) -> int:
        return len(self._rules)
