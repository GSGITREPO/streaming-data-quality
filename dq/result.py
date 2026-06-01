"""Result objects returned by validation — designed to serialize cleanly."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .severity import Severity


@dataclass(frozen=True)
class Violation:
    """A single failed check against a record."""

    rule_name: str
    field: str | None
    message: str
    severity: Severity

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule_name,
            "field": self.field,
            "message": self.message,
            "severity": str(self.severity),
        }


@dataclass
class ValidationResult:
    """Per-record outcome of running a RuleSet."""

    violations: list[Violation] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """A record is valid if no ERROR-severity violations fired."""
        return not any(v.severity is Severity.ERROR for v in self.violations)

    @property
    def has_warnings(self) -> bool:
        return any(v.severity is Severity.WARN for v in self.violations)

    @property
    def errors(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.WARN]

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "violations": [v.to_dict() for v in self.violations],
        }


@dataclass
class BatchSummary:
    """Aggregate outcome of validating a batch of records."""

    passed: int = 0
    failed: int = 0
    _by_rule: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return self.passed + self.failed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 1.0

    def record_violation(self, rule_name: str) -> None:
        self._by_rule[rule_name] = self._by_rule.get(rule_name, 0) + 1

    def violation_counts_by_rule(self) -> dict[str, int]:
        """Which rules fail most — feed a data-quality dashboard with this."""
        return dict(sorted(self._by_rule.items(), key=lambda kv: kv[1], reverse=True))

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "failed": self.failed,
            "total": self.total,
            "pass_rate": round(self.pass_rate, 4),
            "violation_counts_by_rule": self.violation_counts_by_rule(),
        }
