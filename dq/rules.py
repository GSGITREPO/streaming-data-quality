"""Built-in data-quality rules.

A Rule is a small object with a ``check(record) -> Violation | None`` method.
Returning ``None`` means the record passed that rule. Rules are deliberately
simple callables so the per-record hot path stays fast.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Iterable

from .result import Violation
from .severity import Severity

# Sentinel distinguishing "key absent" from "value is None".
_MISSING = object()


class Rule:
    """Base class. Subclasses implement ``check``."""

    name: str = "rule"

    def __init__(self, field: str | None = None, *, severity: Severity = Severity.ERROR):
        self.field = field
        self.severity = severity

    def _value(self, record: dict[str, Any]) -> Any:
        return record.get(self.field, _MISSING) if self.field is not None else record

    def _violation(self, message: str) -> Violation:
        return Violation(
            rule_name=self.name,
            field=self.field,
            message=message,
            severity=self.severity,
        )

    def check(self, record: dict[str, Any]) -> Violation | None:  # pragma: no cover
        raise NotImplementedError


class NotNull(Rule):
    """The field must be present and not None."""

    name = "not_null"

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING:
            return self._violation(f"field '{self.field}' is missing")
        if value is None:
            return self._violation(f"field '{self.field}' is null")
        return None


class OfType(Rule):
    """The field's value must be an instance of the expected type(s).

    Note: ``bool`` is a subclass of ``int`` in Python; if you require a strict
    int, pass ``strict_int=True``.
    """

    name = "of_type"

    def __init__(
        self,
        field: str,
        expected: type | tuple[type, ...],
        *,
        strict_int: bool = False,
        severity: Severity = Severity.ERROR,
    ):
        super().__init__(field, severity=severity)
        self.expected = expected
        self.strict_int = strict_int

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING or value is None:
            return None  # NotNull owns presence; OfType only types real values
        if self.strict_int and isinstance(value, bool):
            return self._violation(f"field '{self.field}' is bool, expected int")
        if not isinstance(value, self.expected):
            got = type(value).__name__
            return self._violation(
                f"field '{self.field}' is {got}, expected {self._expected_name()}"
            )
        return None

    def _expected_name(self) -> str:
        if isinstance(self.expected, tuple):
            return " | ".join(t.__name__ for t in self.expected)
        return self.expected.__name__


class InRange(Rule):
    """Numeric value must lie within [minimum, maximum] (either bound optional)."""

    name = "in_range"

    def __init__(
        self,
        field: str,
        *,
        minimum: float | None = None,
        maximum: float | None = None,
        severity: Severity = Severity.ERROR,
    ):
        super().__init__(field, severity=severity)
        self.minimum = minimum
        self.maximum = maximum

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING or value is None:
            return None
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return self._violation(f"field '{self.field}' is not numeric")
        if self.minimum is not None and value < self.minimum:
            return self._violation(f"field '{self.field}' = {value} < min {self.minimum}")
        if self.maximum is not None and value > self.maximum:
            return self._violation(f"field '{self.field}' = {value} > max {self.maximum}")
        return None


class InSet(Rule):
    """Value must be one of an allowed set."""

    name = "in_set"

    def __init__(
        self,
        field: str,
        allowed: Iterable[Any],
        *,
        severity: Severity = Severity.ERROR,
    ):
        super().__init__(field, severity=severity)
        self.allowed = set(allowed)

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING or value is None:
            return None
        if value not in self.allowed:
            return self._violation(
                f"field '{self.field}' = {value!r} not in allowed set"
            )
        return None


class MatchesRegex(Rule):
    """String value must fully match a regular expression."""

    name = "matches_regex"

    def __init__(
        self,
        field: str,
        pattern: str,
        *,
        severity: Severity = Severity.ERROR,
    ):
        super().__init__(field, severity=severity)
        self.pattern = re.compile(pattern)

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING or value is None:
            return None
        if not isinstance(value, str):
            return self._violation(f"field '{self.field}' is not a string")
        if self.pattern.fullmatch(value) is None:
            return self._violation(
                f"field '{self.field}' = {value!r} does not match {self.pattern.pattern}"
            )
        return None


class MaxLength(Rule):
    """String/collection length must not exceed a maximum."""

    name = "max_length"

    def __init__(self, field: str, maximum: int, *, severity: Severity = Severity.ERROR):
        super().__init__(field, severity=severity)
        self.maximum = maximum

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING or value is None:
            return None
        try:
            length = len(value)
        except TypeError:
            return self._violation(f"field '{self.field}' has no length")
        if length > self.maximum:
            return self._violation(
                f"field '{self.field}' length {length} > max {self.maximum}"
            )
        return None


class Custom(Rule):
    """Bring-your-own predicate. ``predicate(value) -> bool``; True means valid.

    If ``field`` is None the predicate receives the whole record, enabling
    cross-field checks (e.g. ``end_date >= start_date``).
    """

    name = "custom"

    def __init__(
        self,
        predicate: Callable[[Any], bool],
        *,
        field: str | None = None,
        message: str = "custom predicate failed",
        name: str | None = None,
        severity: Severity = Severity.ERROR,
    ):
        super().__init__(field, severity=severity)
        self.predicate = predicate
        self.message = message
        if name:
            self.name = name

    def check(self, record: dict[str, Any]) -> Violation | None:
        value = self._value(record)
        if value is _MISSING:
            value = None
        try:
            ok = bool(self.predicate(value))
        except Exception as exc:  # a throwing predicate is a failed check, not a crash
            return self._violation(f"{self.message} (raised {type(exc).__name__})")
        return None if ok else self._violation(self.message)
