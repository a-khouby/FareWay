"""Evaluate a full batch before pagination. No database or answer key access."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from app.models import Expense, Trip
from app.policy import (
    ALLOWED_CATEGORIES,
    DAILY_MEAL_CAP_CENTS,
    HOTEL_NIGHTLY_CAP_CENTS,
    ISSUE_TYPES,
    RECEIPT_REQUIRED_CENTS,
)


@dataclass(frozen=True)
class Finding:
    issue_type: str
    message: str
    original_id: int | None = None
    actual_cents: int | None = None
    limit_cents: int | None = None
    possible_meal_total_cents: int | None = None


def check_expenses(
    expenses: Iterable[Expense], trips: Iterable[Trip]
) -> dict[int, list[Finding]]:
    windows = {(t.company_id, t.employee_id, t.id): t for t in trips}
    seen: dict[tuple, int] = {}
    meals: dict[tuple[int, int, date], int] = defaultdict(int)
    flagged = {}
    caps = {name.strip().casefold(): value for name, value in HOTEL_NIGHTLY_CAP_CENTS.items()}
    rows = sorted(expenses, key=lambda row: row.id)
    submitted = Counter()
    for row in rows:
        if row.category == "meals":
            submitted[row.company_id, row.employee_id, row.date] += row.amount_cents

    # IDs give a stable submission order when we only have calendar dates.
    for e in rows:
        findings = []
        owner = (e.company_id, e.employee_id)
        key = (*owner, e.date, e.merchant.strip().casefold(), e.amount_cents,
               e.category, e.city.strip().casefold())
        if e.category == "meals":
            key += ((e.memo or "").strip().casefold(), e.payment_method, e.trip_id)
        original = seen.setdefault(key, e.id)
        if original != e.id:
            total = submitted[(*owner, e.date)] if e.category == "meals" else 0
            risk = total > DAILY_MEAL_CAP_CENTS
            findings.append(Finding(
                "duplicate", f"Possible duplicate of #{original}. Verify both charges.",
                original_id=original,
                possible_meal_total_cents=total if risk else None,
                limit_cents=DAILY_MEAL_CAP_CENTS if risk else None,
            ))

        if e.amount_cents >= RECEIPT_REQUIRED_CENTS and not e.has_receipt:
            findings.append(Finding(
                "missing_receipt", ISSUE_TYPES["missing_receipt"],
                actual_cents=e.amount_cents, limit_cents=RECEIPT_REQUIRED_CENTS,
            ))

        trip = windows.get((*owner, e.trip_id))
        if trip and not trip.start_date <= e.date <= trip.end_date:
            findings.append(Finding("outside_trip", ISSUE_TYPES["outside_trip"]))

        if e.category not in ALLOWED_CATEGORIES:
            findings.append(Finding("personal", "Review this category for possible personal use."))

        if e.category == "lodging":
            cap = caps.get(e.city.strip().casefold())
            if cap is not None and e.amount_cents > cap:
                findings.append(Finding(
                    "hotel_over_cap", ISSUE_TYPES["hotel_over_cap"],
                    actual_cents=e.amount_cents, limit_cents=cap,
                ))

        # A repeated receipt should not manufacture a second policy violation.
        if e.category == "meals" and original == e.id:
            day = (*owner, e.date)
            meals[day] += e.amount_cents
            if meals[day] > DAILY_MEAL_CAP_CENTS:
                findings.append(Finding(
                    "meal_over_cap", ISSUE_TYPES["meal_over_cap"],
                    actual_cents=meals[day], limit_cents=DAILY_MEAL_CAP_CENTS,
                ))

        if findings:
            flagged[e.id] = findings
    return flagged
