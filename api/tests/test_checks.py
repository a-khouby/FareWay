from datetime import date, timedelta

import pytest

from app.checks.engine import Finding, check_expenses
from app.evaluation.scorecard import score
from app.models import Expense, Trip
from app.policy import ISSUE_TYPES

DAY = date(2026, 1, 12)


def charge(key, amount, **changes):
    fields = dict(
        id=key, amount_cents=amount, company_id=1, employee_id=1, trip_id=1,
        date=DAY, merchant="Cafe", city="Seattle", category="ground",
        has_receipt=True, payment_method="personal_card", memo="",
    )
    return Expense(**(fields | changes))


@pytest.mark.parametrize("amount, category, receipt, expected", [
    (7499, "ground", False, set()),
    (7500, "ground", False, {"missing_receipt"}),
    (26000, "lodging", True, set()),
    (26001, "lodging", False, {"hotel_over_cap", "missing_receipt"}),
    (9000, "client_entertainment", True, set()),
    (100, "other", True, {"personal"}),
])
def test_policy_boundaries(amount, category, receipt, expected):
    row = charge(1, amount, category=category, has_receipt=receipt)
    assert {f.issue_type for f in check_expenses([row], []).get(1, [])} == expected


def test_meal_totals_and_duplicates():
    rows = [
        charge(1, 4000), charge(2, 3500), charge(3, 4000, merchant=" CAFE "),
        charge(4, 1, trip_id=2), charge(5, 4000, employee_id=2),
        charge(6, 4000, company_id=2), charge(7, 4000, date=DAY + timedelta(days=1)),
    ]
    for row in rows:
        row.category = "meals"
    flags = check_expenses(reversed(rows), [])
    assert set(flags) == {3, 4}
    assert len(flags[3]) == 1 and flags[3][0].original_id == 1
    assert flags[4][0].issue_type == "meal_over_cap"
    assert flags[4][0].actual_cents == 7501


def test_trip_dates_are_inclusive_and_scoped():
    trip = Trip(id=1, company_id=1, employee_id=1, start_date=DAY,
                end_date=DAY + timedelta(days=1))
    rows = [charge(i, 100, date=DAY + timedelta(days=i - 2)) for i in range(1, 5)]
    rows += [charge(5, 200, trip_id=None, date=DAY - timedelta(days=1)),
             charge(6, 300, company_id=2, date=DAY - timedelta(days=1))]
    flags = check_expenses(rows, [trip])
    assert set(flags) == {1, 4}
    assert all(items[0].issue_type == "outside_trip" for items in flags.values())


def test_score_requires_both_id_and_type():
    results = score({1: [Finding("personal", ""), Finding("duplicate", "")]},
                    [(1, "personal"), (2, "duplicate")])
    assert results.overall.precision == results.overall.recall == results.overall.f1 == 0.5
    assert results.by_rule["duplicate"].f1 == 0
    assert score({}, []).overall.f1 is None


def test_seeded_detection_and_scorecard(seeded_client):
    client, data = seeded_client
    expected = {(i.expense_id, i.issue_type) for i in data.issues}
    assert {kind for _, kind in expected} == set(ISSUE_TYPES)
    found = set()
    offset = 0
    while offset <= len(data.expenses):
        response = client.get(f"/api/expenses/flagged?limit=37&offset={offset}")
        assert response.status_code == 200
        page = response.json()
        if not page:
            break
        assert len(page) <= 37
        for row in page:
            found.update((row["id"], f["issue_type"]) for f in row["findings"])
        offset += len(page)
    assert found == expected
    result = client.get("/api/scorecard").json()
    assert result["overall"]["true_positives"] == len(expected)
    assert result["overall"]["f1"] == 1
    assert all(result["by_rule"][kind]["recall"] == 1 for kind in ISSUE_TYPES)


def test_detail_and_validation(seeded_client):
    client, data = seeded_client
    for kind in ISSUE_TYPES:
        key = next(i.expense_id for i in data.issues if i.issue_type == kind)
        row = client.get(f"/api/expenses/{key}/checks").json()
        assert row["id"] == key
        assert [f["issue_type"] for f in row["findings"]] == [kind]
    bad = {i.expense_id for i in data.issues}
    clean = next(e.id for e in data.expenses if e.id not in bad)
    assert client.get(f"/api/expenses/{clean}/checks").json()["findings"] == []
    assert client.get("/api/expenses/9999999/checks").status_code == 404
    assert client.get("/api/expenses/flagged?limit=101").status_code == 422
    assert client.get("/api/expenses/flagged?offset=-1").status_code == 422


@pytest.mark.parametrize("city", [" Seattle ", "seATTLE", " SEATTLE  "])
def test_hotel_city_normalization(city):
    hotel = charge(1, 26001, category="lodging", city=city)
    assert check_expenses([hotel], [])[1][0].issue_type == "hotel_over_cap"


@pytest.mark.parametrize("difference", [{"memo": "Dinner"}, {"payment_method": "corporate_card"}, {"trip_id": 2}])
def test_distinct_matching_meals_count(difference):
    rows = [charge(1, 4000, category="meals"), charge(2, 4000, category="meals", **difference)]
    assert check_expenses(rows, [])[2][0].issue_type == "meal_over_cap"


def test_unresolved_meals_show_possible_overage():
    rows = [charge(i, 4000, category="meals") for i in (1, 2)]
    finding, = check_expenses(rows, [])[2]
    assert finding.issue_type == "duplicate"
    assert finding.possible_meal_total_cents == 8000
    assert finding.limit_cents == 7500


@pytest.mark.parametrize("seed", [7, 42, 99])
def test_additional_companies(seed):
    from app.seed.generator import generate_company

    company = generate_company(seed=seed)
    result = score(check_expenses(company.expenses, company.trips),
                   ((item.expense_id, item.issue_type) for item in company.issues))
    assert result.overall.f1 == 1, result.overall


def test_page_boundary_matches_full_list(seeded_client):
    client, _ = seeded_client
    def page(limit, offset):
        return client.get(f"/api/expenses/flagged?limit={limit}&offset={offset}").json()

    rows = page(50, 0)
    assert len(rows) == len({row["id"] for row in rows}) == 50
    assert rows == page(25, 0) + page(25, 25)
