"""Checks the summary and expense list endpoints against the fake company."""


def test_summary_totals_match_the_data(seeded_client):
    client, data = seeded_client
    body = client.get("/api/summary").json()
    assert body["company"] == "Northwind Medical Supply"
    assert body["total_cents"] == sum(e.amount_cents for e in data.expenses)
    assert body["expense_count"] == len(data.expenses)
    assert body["trip_count"] == len(data.trips)
    assert sum(m["amount_cents"] for m in body["by_month"]) == body["total_cents"]
    assert sum(c["amount_cents"] for c in body["by_category"]) == body["total_cents"]


def test_expenses_newest_first_and_limited(seeded_client):
    client, _ = seeded_client
    rows = client.get("/api/expenses?limit=10").json()
    assert len(rows) == 10
    dates = [r["date"] for r in rows]
    assert dates == sorted(dates, reverse=True)


def test_expense_list_rejects_bad_paging(seeded_client):
    client, _ = seeded_client
    assert client.get("/api/expenses?limit=1000").status_code == 422
    assert client.get("/api/expenses?limit=-1").status_code == 422
    assert client.get("/api/expenses?offset=abc").status_code == 422


def test_summary_rejects_bad_year(seeded_client):
    client, _ = seeded_client
    assert client.get("/api/summary?year=1' OR 1=1").status_code == 422
    assert client.get("/api/summary?year=99999").status_code == 422
