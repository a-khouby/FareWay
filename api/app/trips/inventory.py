"""Simulated flights and hotels for planning, until real booking (Duffel) is connected.

Everything here is made up but realistic, and deterministic: the same route and date
always give the same options, so plans and tests are repeatable. The planner only talks
to the `Inventory` interface, so swapping in a real provider later won't change it.
"""

import hashlib
import random
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.policy import HOTEL_NIGHTLY_CAP_CENTS
from app.trips.places import AIRPORTS, TZ_OFFSET_FROM_PT, flight_minutes, miles_between

AIRLINES = [
    ("United", "UA", False), ("Delta", "DL", False), ("American", "AA", False),
    ("Alaska", "AS", False), ("Southwest", "WN", False), ("JetBlue", "B6", False),
    ("Spirit", "NK", True), ("Frontier", "F9", True),
]
DEPARTURES = [6 * 60 + 0, 6 * 60 + 45, 8 * 60 + 5, 9 * 60 + 40, 11 * 60 + 15, 13 * 60 + 30, 16 * 60 + 5, 18 * 60 + 45]


@dataclass(frozen=True)
class Flight:
    airline: str
    code: str
    number: str
    origin: str
    dest: str
    day: date
    depart: int  # minutes after midnight, local time at origin
    arrive: int  # minutes after midnight, local time at destination
    stops: int
    budget: bool
    price_cents: int  # cheapest fare
    seats: frozenset[str]  # seat types still open: window, aisle, middle
    exit_row: bool
    # Set only for real (Duffel) offers:
    offer_id: str | None = None
    passenger_id: str | None = None
    currency: str = "USD"
    refundable: bool | None = None  # None means "use the simulated fare types"
    changeable: bool | None = None
    source: str = "test inventory"

    @property
    def flight_no(self) -> str:
        return f"{self.code} {self.number}"


@dataclass(frozen=True)
class Hotel:
    name: str
    address: str
    city: str
    nightly_cents: int
    miles_to_center: float
    miles_to_airport: float
    amenities: tuple[str, ...] = field(default=())


class Inventory(Protocol):
    def flights(self, origin: str, dest: str, day: date) -> list[Flight]: ...
    def hotels(self, city: str) -> list[Hotel]: ...


def _rng(*parts: object) -> random.Random:
    seed = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(seed[:16], 16))  # nosec B311 - fake inventory, not security


class SimulatedInventory:
    def flights(self, origin: str, dest: str, day: date) -> list[Flight]:
        a, b = AIRPORTS[origin], AIRPORTS[dest]
        rng = _rng("flights", a, b, day)
        base = 9000 + miles_between(a, b) * 14  # cents
        tz = TZ_OFFSET_FROM_PT[b] - TZ_OFFSET_FROM_PT[a]
        out = []
        for i, dep in enumerate(DEPARTURES):
            name, code, budget = AIRLINES[rng.randrange(len(AIRLINES))]
            stops = 1 if rng.random() < 0.2 else 0
            minutes = flight_minutes(a, b) + stops * rng.randint(70, 120)
            price = base * rng.uniform(0.85, 1.25)
            if budget:
                price *= 0.7
            if dep < 8 * 60:
                price *= 0.9  # early flights are cheaper
            if stops:
                price *= 0.85
            seat_roll = rng.random()
            seats = {"window", "aisle", "middle"} if seat_roll > 0.35 else (
                {"middle"} if seat_roll < 0.12 else {"aisle", "middle"} if seat_roll < 0.24 else {"window", "middle"})
            out.append(Flight(
                airline=name, code=code, number=str(rng.randint(100, 2999)), origin=a, dest=b, day=day,
                depart=dep, arrive=dep + minutes + tz * 60, stops=stops, budget=budget,
                price_cents=int(price // 100 * 100 + 0), seats=frozenset(seats), exit_row=rng.random() < 0.4,
            ))
        return out

    def hotels(self, city: str) -> list[Hotel]:
        cap = HOTEL_NIGHTLY_CAP_CENTS[city]
        rng = _rng("hotels", city)
        return [
            Hotel(f"Central {city} Hotel", f"{rng.randint(100, 900)} Main St, {city}", city,
                  int(cap * 0.92) // 100 * 100, 0.4, 18.0, ("Walk to downtown", "Free Wi-Fi")),
            Hotel(f"{city} Midtown Suites", f"{rng.randint(1000, 2900)} Park Ave, {city}", city,
                  int(cap * 0.72) // 100 * 100, 2.5, 15.0, ("Breakfast included",)),
            Hotel(f"{AIRPORTS[city]} Airport Inn", f"{rng.randint(10, 99)} Airport Blvd, {city}", city,
                  int(cap * 0.55) // 100 * 100, 9.0, 2.0, ("Free airport shuttle",)),
        ]
