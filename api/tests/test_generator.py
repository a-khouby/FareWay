"""Checks the fake company generator: repeatable, realistic, and its answer key is correct."""

from collections import Counter, defaultdict

from app.policy import DAILY_MEAL_CAP_CENTS, HOTEL_NIGHTLY_CAP_CENTS, ISSUE_TYPES, RECEIPT_REQUIRED_CENTS
from app.seed.generator import generate_company

DATA = generate_company(seed=42)


def test_same_seed_gives_same_company():
    again = generate_company(seed=42)
    assert [(e.merchant, e.amount_cents, e.date) for e in again.expenses] == [
        (e.merchant, e.amount_cents, e.date) for e in DATA.expenses
    ]


def test_different_seed_gives_different_company():
    other = generate_company(seed=7)
    assert [e.amount_cents for e in other.expenses] != [e.amount_cents for e in DATA.expenses]


def test_company_has_every_role():
    roles = Counter(e.role for e in DATA.employees)
    assert roles["owner"] == 1
    assert roles["finance_admin"] == 1
    assert roles["travel_booker"] == 1
    assert roles["manager"] == 3
    assert roles["traveler"] == 15


def test_everyone_but_the_owner_has_a_manager():
    ids = {e.id for e in DATA.employees}
    for emp in DATA.employees:
        if emp.role == "owner":
            assert emp.manager_id is None
        else:
            assert emp.manager_id in ids


def test_a_full_year_of_travel():
    assert len(DATA.trips) >= 100
    assert len(DATA.expenses) >= 2000
    months = {t.start_date.month for t in DATA.trips}
    assert months == set(range(1, 13))


def test_trips_for_one_person_never_overlap():
    by_emp = defaultdict(list)
    for t in DATA.trips:
        by_emp[t.employee_id].append(t)
    for trips in by_emp.values():
        trips.sort(key=lambda t: t.start_date)
        for a, b in zip(trips, trips[1:]):
            assert b.start_date > a.end_date


def test_about_six_percent_of_expenses_have_planted_problems():
    share = len(DATA.issues) / len(DATA.expenses)
    assert 0.04 < share < 0.08
    assert {i.issue_type for i in DATA.issues} == set(ISSUE_TYPES)


def test_clean_expenses_follow_the_policy():
    """Every expense NOT in the answer key must follow the rules, or the scores would be wrong."""
    flagged = {i.expense_id for i in DATA.issues}
    trips = {t.id: t for t in DATA.trips}
    meals_per_day = defaultdict(int)

    for e in DATA.expenses:
        if e.category == "meals":
            meals_per_day[(e.employee_id, e.date)] += e.amount_cents
        if e.id in flagged:
            continue
        if e.category == "lodging":
            assert e.amount_cents <= HOTEL_NIGHTLY_CAP_CENTS[e.city]
        if e.amount_cents >= RECEIPT_REQUIRED_CENTS:
            assert e.has_receipt
        if e.trip_id:
            trip = trips[e.trip_id]
            assert trip.start_date <= e.date <= trip.end_date
        assert e.category != "other"

    flagged_days = {
        (e.employee_id, e.date) for e in DATA.expenses if e.id in flagged and e.category == "meals"
    }
    for day, total in meals_per_day.items():
        if day not in flagged_days:
            assert total <= DAILY_MEAL_CAP_CENTS, day


def test_planted_problems_really_break_the_rules():
    by_id = {e.id: e for e in DATA.expenses}
    trips = {t.id: t for t in DATA.trips}
    for issue in DATA.issues:
        e = by_id[issue.expense_id]
        if issue.issue_type == "hotel_over_cap":
            assert e.amount_cents > HOTEL_NIGHTLY_CAP_CENTS[e.city]
        elif issue.issue_type == "missing_receipt":
            assert not e.has_receipt and e.amount_cents >= RECEIPT_REQUIRED_CENTS
        elif issue.issue_type == "outside_trip":
            assert e.date > trips[e.trip_id].end_date
        elif issue.issue_type == "personal":
            assert e.category == "other"
        elif issue.issue_type == "duplicate":
            twins = [
                x for x in DATA.expenses
                if x.id != e.id and (x.employee_id, x.date, x.merchant, x.amount_cents)
                == (e.employee_id, e.date, e.merchant, e.amount_cents)
            ]
            assert twins
