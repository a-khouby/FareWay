"""Compare exact (expense ID, rule) pairs, including multiple issues per charge."""

from collections.abc import Iterable

from pydantic import BaseModel

from app.checks.engine import Finding
from app.policy import ISSUE_TYPES


class Metrics(BaseModel):
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float | None
    recall: float | None
    f1: float | None


class Scorecard(BaseModel):
    overall: Metrics
    by_rule: dict[str, Metrics]


def _metrics(found: set, expected: set) -> Metrics:
    hits = len(found & expected)
    total = len(found) + len(expected)
    return Metrics(
        true_positives=hits,
        false_positives=len(found) - hits,
        false_negatives=len(expected) - hits,
        precision=hits / len(found) if found else None,
        recall=hits / len(expected) if expected else None,
        f1=2 * hits / total if total else None,
    )


def score(
    findings: dict[int, list[Finding]], labels: Iterable[tuple[int, str]]
) -> Scorecard:
    found = {(key, f.issue_type) for key, items in findings.items() for f in items}
    expected = set(labels)
    return Scorecard(
        overall=_metrics(found, expected),
        by_rule={
            kind: _metrics(
                {i for i, k in found if k == kind},
                {i for i, k in expected if k == kind},
            )
            for kind in ISSUE_TYPES
        },
    )
