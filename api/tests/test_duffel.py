"""Tests for the Duffel connection, using a stand-in that answers like Duffel's API."""

import json
from datetime import date

import httpx
import pytest

from app.main import app
from app.routes.profile import ProfileIn
from app.trips.duffel import DuffelClient, DuffelError, DuffelInventory, get_duffel_inventory, offer_to_flight

DAY = "2027-01-11"


def offer(oid, carrier, number, dep, arr, amount, stops=0, refund=False, change=True, currency="USD",
          origin="SFO", dest="DEN"):
    segs = [{
        "departing_at": f"{DAY}T{dep}:00", "arriving_at": f"{DAY}T{arr}:00",
        "origin": {"iata_code": origin}, "destination": {"iata_code": dest},
        "marketing_carrier": {"iata_code": carrier, "name": carrier},
        "marketing_carrier_flight_number": number, "operating_carrier": {"iata_code": carrier},
    }]
    if stops:
        segs = segs + [dict(segs[0])]
    return {
        "id": oid, "total_amount": f"{amount:.2f}", "total_currency": currency,
        "owner": {"name": {"UA": "United Airlines", "NK": "Spirit Airlines", "ZZ": "Duffel Airways"}.get(carrier, carrier),
                  "iata_code": carrier},
        "slices": [{"segments": segs}],
        "passengers": [{"id": "pas_0000AbCdEfGhIjKl"}],
        "conditions": {"refund_before_departure": {"allowed": refund}, "change_before_departure": {"allowed": change}},
    }


OFFERS = [
    offer("off_0000EarlyCheap01", "UA", "101", "06:00", "09:30", 120.0),
    offer("off_0000SpiritCheap1", "NK", "202", "10:00", "13:30", 90.0),
    offer("off_0000GoodUnited01", "UA", "303", "09:40", "13:10", 189.0),
    offer("off_0000Refundable01", "ZZ", "404", "11:15", "14:45", 310.0, refund=True),
]


class FakeDuffel:
    """Stands in for api.duffel.com and records what FareWay sent."""

    def __init__(self):
        self.requests = []
        self.orders = 0
        self.price_bump = 1.0
        self.offers = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.headers["Duffel-Version"] == "v2"
        assert request.headers["Authorization"].startswith("Bearer duffel_test_")
        path = request.url.path
        if path == "/air/offer_requests" and request.method == "POST":
            body = json.loads(request.content)["data"]
            sl = body["slices"][0]
            offers = [offer(o["id"].replace("0000", sl["origin"][:2] + sl["destination"][:2]), o["owner"]["iata_code"],
                            o["slices"][0]["segments"][0]["marketing_carrier_flight_number"],
                            o["slices"][0]["segments"][0]["departing_at"][11:16],
                            o["slices"][0]["segments"][0]["arriving_at"][11:16],
                            float(o["total_amount"]), refund=o["conditions"]["refund_before_departure"]["allowed"],
                            origin=sl["origin"], dest=sl["destination"]) for o in OFFERS]
            for o in offers:
                for seg in o["slices"][0]["segments"]:
                    seg["departing_at"] = sl["departure_date"] + seg["departing_at"][10:]
                    seg["arriving_at"] = sl["departure_date"] + seg["arriving_at"][10:]
            self.offers.update({o["id"]: o for o in offers})
            return httpx.Response(201, json={"data": {"offers": offers}})
        if path.startswith("/air/offers/"):
            oid = path.rsplit("/", 1)[1]
            if oid not in self.offers:
                return httpx.Response(404, json={"errors": [{"code": "not_found"}]})
            o = json.loads(json.dumps(self.offers[oid]))
            o["total_amount"] = f"{float(o['total_amount']) * self.price_bump:.2f}"
            return httpx.Response(200, json={"data": o})
        if path == "/air/orders":
            self.orders += 1
            data = json.loads(request.content)["data"]
            assert data["payments"][0]["type"] == "balance"
            assert data["passengers"][0]["given_name"] == "Omar"
            return httpx.Response(201, json={"data": {
                "id": f"ord_000{self.orders}", "booking_reference": f"RZPVD{self.orders}",
                "total_amount": data["payments"][0]["amount"], "total_currency": data["payments"][0]["currency"],
            }})
        return httpx.Response(404, json={"errors": [{"code": "not_found"}]})


@pytest.fixture
def duffel():
    fake = FakeDuffel()
    inv = DuffelInventory(DuffelClient("duffel_test_fake", transport=httpx.MockTransport(fake.handler)))
    app.dependency_overrides[get_duffel_inventory] = lambda: inv
    yield fake
    app.dependency_overrides.pop(get_duffel_inventory, None)


TRIP = {"home": "San Francisco", "stops": [{"city": "Denver", "meeting_date": "2027-01-12"}], "return_date": "2027-01-13"}
PROFILE = {"title": "mr", "given_name": "Omar", "family_name": "Garcia", "gender": "m", "born_on": "1990-04-02",
           "phone_number": "(415) 555-0123", "email": "omar@northwind.example"}


def test_live_tokens_are_refused():
    with pytest.raises(DuffelError):
        DuffelClient("duffel_live_realmoney")


def test_offers_become_flights():
    f = offer_to_flight(OFFERS[2], date(2027, 1, 11))
    assert (f.code, f.number, f.depart, f.arrive, f.price_cents, f.stops) == ("UA", "303", 580, 790, 18900, 0)
    assert f.offer_id == "off_0000GoodUnited01" and f.changeable and not f.refundable
    assert offer_to_flight({"id": "off_broken"}, date(2027, 1, 11)) is None


def test_plan_uses_duffel_and_follows_the_rules(seeded_client, duffel):
    client, _ = seeded_client
    body = client.post("/api/trips/plan", json={"request": TRIP}).json()
    assert body["flight_source"] == "Duffel test mode"
    assert body["bookable"] is True
    first = body["legs"][0]
    # Skips the 6 AM flight and the Spirit flight, picks the 9:40 United.
    assert first["flight"].startswith("United Airlines UA 303")
    assert any("6:00 AM" in n or "Spirit" in n for n in body["notes"])


def test_refundable_only_uses_refundable_offers(seeded_client, duffel):
    client, _ = seeded_client
    body = client.post("/api/trips/plan", json={"request": TRIP, "fare_type": "refundable"}).json()
    assert all("ZZ" in leg["flight"] for leg in body["legs"])


def test_searches_are_cached(seeded_client, duffel):
    client, _ = seeded_client
    client.post("/api/trips/plan", json={"request": TRIP})
    client.post("/api/trips/plan", json={"request": TRIP, "fare_type": "changeable"})
    searches = [r for r in duffel.requests if r.url.path == "/air/offer_requests"]
    assert len(searches) == 2  # one per leg, reused by the second plan


def test_booking_needs_a_profile_then_books_and_adds_expenses(seeded_client, duffel):
    client, _ = seeded_client
    plan = client.post("/api/trips/plan", json={"request": TRIP}).json()
    legs = [{"offer_id": l["offer_id"], "fare_cents": l["fare_cents"]} for l in plan["legs"]]
    r = client.post("/api/trips/book", json={"request": TRIP, "legs": legs, "confirm": True})
    assert r.status_code == 422 and "Settings" in r.json()["detail"]

    assert client.put("/api/profile", json=PROFILE).status_code == 200
    profile = client.get("/api/profile").json()
    assert profile["complete"] and profile["phone_last4"] == "0123"
    assert "1990" not in json.dumps(profile) and "555" not in json.dumps(profile)

    r = client.post("/api/trips/book", json={"request": TRIP, "legs": legs, "confirm": True})
    assert r.status_code == 200, r.text
    refs = [b["booking_reference"] for b in r.json()["bookings"]]
    assert refs == ["RZPVD1", "RZPVD2"]
    rows = client.get("/api/expenses?limit=50").json()
    assert sum(1 for x in rows if x["category"] == "airfare" and x["merchant"] == "United Airlines") >= 2


def test_booking_stops_if_a_price_went_up(seeded_client, duffel):
    client, _ = seeded_client
    client.put("/api/profile", json=PROFILE)
    plan = client.post("/api/trips/plan", json={"request": TRIP}).json()
    legs = [{"offer_id": l["offer_id"], "fare_cents": l["fare_cents"]} for l in plan["legs"]]
    duffel.price_bump = 1.2
    before = duffel.orders
    r = client.post("/api/trips/book", json={"request": TRIP, "legs": legs, "confirm": True})
    assert r.status_code == 409
    assert duffel.orders == before  # nothing was booked


def test_booking_requires_explicit_confirmation(seeded_client, duffel):
    client, _ = seeded_client
    legs = [{"offer_id": "off_0000GoodUnited01", "fare_cents": 18900}]
    assert client.post("/api/trips/book", json={"request": TRIP, "legs": legs}).status_code == 422
    assert client.post("/api/trips/book", json={"request": TRIP, "legs": legs, "confirm": False}).status_code == 422
    bad = [{"offer_id": "../../air/orders", "fare_cents": 100}]
    assert client.post("/api/trips/book", json={"request": TRIP, "legs": bad, "confirm": True}).status_code == 422


def test_without_duffel_booking_is_off_and_plans_use_test_inventory(seeded_client):
    client, _ = seeded_client
    body = client.post("/api/trips/plan", json={"request": TRIP}).json()
    assert body["flight_source"] == "test inventory" and body["bookable"] is False
    legs = [{"offer_id": "off_0000GoodUnited01", "fare_cents": 18900}]
    assert client.post("/api/trips/book", json={"request": TRIP, "legs": legs, "confirm": True}).status_code == 503


def test_duffel_outage_falls_back_to_test_inventory(seeded_client):
    client, _ = seeded_client
    def down(request):
        raise httpx.ConnectError("down")
    inv = DuffelInventory(DuffelClient("duffel_test_fake", transport=httpx.MockTransport(down)))
    app.dependency_overrides[get_duffel_inventory] = lambda: inv
    try:
        body = client.post("/api/trips/plan", json={"request": TRIP}).json()
    finally:
        app.dependency_overrides.pop(get_duffel_inventory, None)
    assert body["flight_source"] == "test inventory"
    assert "weren't available" in body["notes"][0]


def test_profile_validation():
    ok = ProfileIn(**PROFILE)
    assert ok.phone_number == "+14155550123"
    for field, bad in [("given_name", "Robert'); DROP TABLE"), ("born_on", "2015-01-01"),
                       ("phone_number", "call me"), ("email", "nope"), ("title", "lord"), ("gender", "x")]:
        with pytest.raises(ValueError):
            ProfileIn(**{**PROFILE, field: bad})
