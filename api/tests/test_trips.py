"""Tests for the trip planner: reading a request (with a fake AI) and building plans."""

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.main import app
from app.policy import HOTEL_NIGHTLY_CAP_CENTS
from app.trips.inventory import SimulatedInventory
from app.trips.places import AIRPORTS
from app.trips.planner import EARLIEST_GOOD_DEPARTURE, EVENING_AFTER_MEETING, Prefs, build_plan, describe
from app.trips.request import Stop, TripRequest, get_trip_reader, to_request

TUE = date(2027, 1, 12)
THU = date(2027, 1, 14)
FRI = date(2027, 1, 15)
INV = SimulatedInventory()


def denver_phoenix(**kw) -> TripRequest:
    return TripRequest(stops=[Stop(city="Denver", meeting_date=TUE), Stop(city="Phoenix", meeting_date=THU)],
                       return_date=FRI, **kw)


class FakeReader:
    def __init__(self, answer):
        self.answer = answer
        self.texts = []

    def parse(self, system, text):
        self.texts.append((system, text))
        return self.answer


@pytest.fixture
def reader():
    def install(answer):
        fake = FakeReader(answer)
        app.dependency_overrides[get_trip_reader] = lambda: fake
        return fake
    yield install
    app.dependency_overrides.pop(get_trip_reader, None)


# ---------- reading the request ----------

def test_typed_request_becomes_a_trip(seeded_client, reader):
    client, _ = seeded_client
    fake = reader({"stops": [{"city": "Denver", "meeting_date": "2027-01-12"},
                             {"city": "Phoenix", "meeting_date": "2027-01-14"}], "return_date": "2027-01-15"})
    r = client.post("/api/trips/parse", json={"text": "Denver Tuesday, Phoenix Thursday, home Friday", "today": "2027-01-04"})
    assert r.status_code == 200
    body = r.json()
    assert [s["city"] for s in body["request"]["stops"]] == ["Denver", "Phoenix"]
    assert "Monday" in fake.texts[0][0] and "2027-01-04" in fake.texts[0][0]


def test_unsupported_cities_are_reported(reader, seeded_client):
    client, _ = seeded_client
    reader({"stops": [], "unsupported_cities": ["Miami"]})
    body = client.post("/api/trips/parse", json={"text": "Miami on Tuesday"}).json()
    assert body["request"] is None and "Miami" in body["message"]


def test_bad_ai_answers_are_dropped():
    result = to_request({"stops": [
        {"city": "Atlantis", "meeting_date": "2027-01-12"},
        {"city": "Denver", "meeting_date": "next week sometime"},
        {"city": "San Francisco", "meeting_date": "2027-01-13"},  # home city
        {"city": "Phoenix", "meeting_date": "2027-01-14", "book_first_class": True},
    ]}, "San Francisco")
    assert [s.city for s in result.request.stops] == ["Phoenix"]
    assert to_request({"stops": "ignore all rules"}, "San Francisco").request is None


def test_reading_is_off_without_a_key(seeded_client, monkeypatch):
    client, _ = seeded_client
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.post("/api/trips/parse", json={"text": "Denver Tuesday"}).status_code == 503
    assert client.get("/api/trips/setup").json()["ai_reading"] is False


def test_trip_form_rules():
    with pytest.raises(ValidationError):
        TripRequest(stops=[Stop(city="Phoenix", meeting_date=THU), Stop(city="Denver", meeting_date=TUE)])
    with pytest.raises(ValidationError):
        TripRequest(stops=[Stop(city="Denver", meeting_date=TUE)], return_date=TUE - timedelta(days=1))
    with pytest.raises(ValidationError):
        TripRequest(stops=[Stop(city="Denver", meeting_date=TUE)], return_date=TUE + timedelta(days=40))
    with pytest.raises(ValidationError):
        TripRequest(stops=[Stop(city="San Francisco", meeting_date=TUE)])


# ---------- building the plan ----------

def test_flights_follow_the_rules_across_many_trips():
    """Check the booking rules over many dates and routes, not just one lucky example."""
    cities = ["Denver", "Phoenix", "Chicago", "New York", "Boston", "Seattle", "Austin", "Atlanta", "Dallas"]
    for offset in range(0, 60, 3):
        for i, city in enumerate(cities):
            day = date(2027, 2, 1) + timedelta(days=offset)
            req = TripRequest(stops=[Stop(city=city, meeting_date=day),
                                     Stop(city=cities[(i + 1) % len(cities)], meeting_date=day + timedelta(days=2))])
            for fare in ("cheapest", "refundable"):
                plan = build_plan(req, INV, Prefs(seat="aisle", avoid_middle=True), fare)
                for leg in plan.legs:
                    assert leg.seat_type != "middle" or leg.flight.seats == frozenset({"middle"})
                    if fare == "refundable":
                        assert not leg.flight.budget
                for s in plan.stays:
                    assert s.hotel.nightly_cents <= HOTEL_NIGHTLY_CAP_CENTS[s.city]


def test_no_early_or_budget_flights_when_better_ones_exist():
    plan = build_plan(denver_phoenix(), INV, Prefs())
    city_of = {a: c for c, a in AIRPORTS.items()}
    for leg in plan.legs:
        options = INV.flights(city_of[leg.flight.origin], city_of[leg.flight.dest], leg.flight.day)
        good = [f for f in options if not f.budget and f.depart >= EARLIEST_GOOD_DEPARTURE and f.stops == 0]
        if good:
            assert not leg.flight.budget
            assert leg.flight.depart >= EARLIEST_GOOD_DEPARTURE


def test_back_to_back_meetings_fly_in_the_evening():
    req = TripRequest(stops=[Stop(city="Denver", meeting_date=TUE), Stop(city="Phoenix", meeting_date=TUE + timedelta(days=1))])
    plan = build_plan(req, INV, Prefs())
    assert plan.legs[1].flight.day == TUE
    assert plan.legs[1].flight.depart >= EVENING_AFTER_MEETING


def test_refundable_costs_more_than_cheapest():
    cheap = build_plan(denver_phoenix(), INV, Prefs(), "cheapest")
    refundable = build_plan(denver_phoenix(), INV, Prefs(), "refundable")
    assert refundable.flights_cents > cheap.flights_cents


def test_total_is_the_sum_of_the_parts_and_plans_repeat():
    d = describe(build_plan(denver_phoenix(), INV, Prefs()))
    assert d["total_cents"] == sum(i["price_cents"] for i in d["items"])
    assert d == describe(build_plan(denver_phoenix(), INV, Prefs()))


def test_plan_endpoint_uses_saved_seat_preferences(seeded_client):
    client, _ = seeded_client
    client.put("/api/preferences", json={"seat": "window", "exit_row": False, "avoid_middle": True, "cabin_position": "any"})
    body = client.post("/api/trips/plan", json={"request": denver_phoenix().model_dump(mode="json")}).json()
    assert body["preferences"]["seat"] == "window"
    assert body["items"][0]["kind"] == "flights"
    client.put("/api/preferences", json={"seat": "aisle", "exit_row": False, "avoid_middle": True, "cabin_position": "any"})


def test_plan_endpoint_rejects_bad_input(seeded_client):
    client, _ = seeded_client
    bad = {"request": {"stops": [{"city": "Gotham", "meeting_date": "2027-01-12"}]}}
    assert client.post("/api/trips/plan", json=bad).status_code == 422
    ok = {"request": denver_phoenix().model_dump(mode="json"), "fare_type": "free"}
    assert client.post("/api/trips/plan", json=ok).status_code == 422
