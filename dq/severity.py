"""Severity levels for data-quality rules."""

from enum import Enum


class Severity(Enum):
    """How a rule violation should be treated.

    ERROR  — the record is invalid; route it to a dead-letter sink.
    WARN   — the record passes but is annotated; useful for soft checks
             (e.g. "price is zero" — odd, but not necessarily a hard reject).
    """

    ERROR = "error"
    WARN = "warn"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value
