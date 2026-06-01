"""streaming-data-quality — a dependency-light data-quality validation library.

Public API re-exported here so callers can simply::

    from dq import RuleSet, NotNull, InRange, Severity
"""

from .severity import Severity
from .result import Violation, ValidationResult, BatchSummary
from .rules import (
    Rule,
    NotNull,
    OfType,
    InRange,
    InSet,
    MatchesRegex,
    MaxLength,
    Custom,
)
from .ruleset import RuleSet

__all__ = [
    "Severity",
    "Violation",
    "ValidationResult",
    "BatchSummary",
    "Rule",
    "NotNull",
    "OfType",
    "InRange",
    "InSet",
    "MatchesRegex",
    "MaxLength",
    "Custom",
    "RuleSet",
]

__version__ = "0.1.0"
