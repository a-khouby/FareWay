"""Duffel: real flight search and booking, in test mode.

Only test tokens (duffel_test_...) are accepted, so FareWay can never make a real booking
or spend real money. Without a token, the planner uses the built-in test inventory.
"""

import logging
import os
import time
from datetime import date, datetime

import httpx

from app.trips.inventory import Flight, Hotel, SimulatedInventory
from app.trips.places import AIRPORTS

logger = logging.getLogger("fareway")

API = "https://api.duffel.com"
BUDGET_AIRLINES = {"NK", "F9", "G4", "SY"}  # Spirit, Frontier, Allegiant, Sun Country
MAX_OFFERS_PER_LEG = 40
CACHE_SECONDS = 600


class DuffelError(Exception):
    """Something went wrong talking to Duffel. The message is safe to show a user."""


class DuffelClient:
    def __init__(self, token: str, transport: httpx.BaseTransport | None = None):
        if not token.startswith("duffel_test_"):
            # Safety: this portfolio app must never book real trips.
            raise DuffelError("Only Duffel test tokens (duffel_test_...) are allowed.")
        self._http = httpx.Client(
            base_url=API,
            timeout=httpx.Timeout(30.0, connect=10.0),
            transport=transport,
            headers={
                "Authorization": f"Bearer {token}",
                "Duffel-Version": "v2",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Accept-Encoding": "gzip",
            },
        )

    def _send(self, method: str, path: str, **kw) -> dict:
        try:
            r = self._http.request(method, path, **kw)
        except httpx.HTTPError:
            logger.warning("duffel request failed path=%s", path)
            raise DuffelError("Couldn't reach Duffel. Check your internet connection and try again.") from None
        if r.status_code >= 400:
            # Log Duffel's error codes (never the token) and show a plain message.
            try:
                codes = [e.get("code") for e in r.json().get("errors", [])]
            except ValueError:
                codes = []
            logger.warning("duffel error path=%s status=%s codes=%s", path, r.status_code, codes)
            if r.status_code == 401:
                raise DuffelError("Duffel didn't accept the token. Check DUFFEL_API_KEY in your .env file.")
            if "offer_no_longer_available" in codes or "offer_expired" in codes:
                raise DuffelError("That flight isn't available anymore. Build the plan again for fresh prices.")
            raise DuffelError("Duffel couldn't complete that request. Try again in a moment.")
        return r.json().get("data", {})

    def search(self, origin: str, dest: str, day: date) -> list[dict]:
        body = {"data": {
            "slices": [{"origin": origin, "destination": dest, "departure_date": day.isoformat()}],
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
            "max_connections": 1,
        }}
        data = self._send("POST", "/air/offer_requests", params={"return_offers": "true", "supplier_timeout": 15000}, json=body)
        return data.get("offers", [])

    def get_offer(self, offer_id: str) -> dict:
        return self._send("GET", f"/air/offers/{offer_id}")

    def create_order(self, offer: dict, passenger: dict) -> dict:
        body = {"data": {
            "type": "instant",
            "selected_offers": [offer["id"]],
            "payments": [{"type": "balance", "currency": offer["total_currency"], "amount": offer["total_amount"]}],
            "passengers": [passenger],
        }}
        return self._send("POST", "/air/orders", json=body)


def _minutes(stamp: str) -> tuple[date, int]:
    t = datetime.fromisoformat(stamp.replace("Z", ""))
    return t.date(), t.hour * 60 + t.minute


def offer_to_flight(offer: dict, day: date) -> Flight | None:
    """Turn one Duffel offer into a Flight the planner understands. Odd offers are skipped."""
    try:
        segments = offer["slices"][0]["segments"]
        first, last = segments[0], segments[-1]
        dep_day, depart = _minutes(first["departing_at"])
        arr_day, arrive = _minutes(last["arriving_at"])
        arrive += (arr_day - dep_day).days * 24 * 60
        carrier = first.get("marketing_carrier") or offer.get("owner") or {}
        code = carrier.get("iata_code") or "??"
        conditions = offer.get("conditions") or {}
        refund = (conditions.get("refund_before_departure") or {}).get("allowed")
        change = (conditions.get("change_before_departure") or {}).get("allowed")
        return Flight(
            airline=(offer.get("owner") or carrier).get("name") or code,
            code=code,
            number=str(first.get("marketing_carrier_flight_number") or ""),
            origin=first["origin"]["iata_code"],
            dest=last["destination"]["iata_code"],
            day=dep_day,
            depart=depart,
            arrive=arrive,
            stops=len(segments) - 1,
            budget=code in BUDGET_AIRLINES,
            price_cents=round(float(offer["total_amount"]) * 100),
            seats=frozenset({"window", "aisle", "middle"}),  # chosen from the seat map at booking
            exit_row=False,
            offer_id=offer["id"],
            passenger_id=(offer.get("passengers") or [{}])[0].get("id"),
            currency=offer.get("total_currency", "USD"),
            refundable=bool(refund),
            changeable=bool(change),
            source="Duffel test mode",
        )
    except (KeyError, IndexError, TypeError, ValueError):
        return None


class DuffelInventory:
    """Real test flights from Duffel; hotels still come from the test inventory for now."""

    def __init__(self, client: DuffelClient):
        self.client = client
        self._hotels = SimulatedInventory()
        self._cache: dict[tuple, tuple[float, list[Flight]]] = {}

    def flights(self, origin: str, dest: str, day: date) -> list[Flight]:
        key = (origin, dest, day)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
        offers = self.client.search(AIRPORTS[origin], AIRPORTS[dest], day)
        flights = [f for f in (offer_to_flight(o, day) for o in offers) if f is not None]
        flights.sort(key=lambda f: f.price_cents)
        flights = flights[:MAX_OFFERS_PER_LEG]
        self._cache[key] = (time.monotonic(), flights)
        return flights

    def hotels(self, city: str) -> list[Hotel]:
        return self._hotels.hotels(city)


_inventory: DuffelInventory | None = None


def get_duffel_inventory() -> DuffelInventory | None:
    """The Duffel inventory when a test token is set, otherwise None."""
    global _inventory
    token = os.getenv("DUFFEL_API_KEY", "").strip()
    if not token:
        return None
    if _inventory is None:
        _inventory = DuffelInventory(DuffelClient(token))
    return _inventory
