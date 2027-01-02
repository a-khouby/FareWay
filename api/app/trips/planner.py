"""Builds the trip plan. This is regular code, not AI: it picks flights, hotels, and
ground transport by total cost, company policy, and the traveler's preferences, and
records why it passed on cheaper options.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

from app.policy import HOTEL_NIGHTLY_CAP_CENTS
from app.trips.inventory import Flight, Hotel, Inventory
from app.trips.places import AIRPORTS
from app.trips.request import TripRequest

FareType = Literal["cheapest", "changeable", "refundable"]
FARE_MULTIPLIER = {"cheapest": 1.0, "changeable": 1.18, "refundable": 1.4}
FARE_LABEL = {"cheapest": "Main cabin", "changeable": "Main cabin, free changes", "refundable": "Fully refundable"}

EARLIEST_GOOD_DEPARTURE = 8 * 60  # no 6 AM flights
LATEST_GOOD_ARRIVAL = 22 * 60
EVENING_AFTER_MEETING = 17 * 60  # when flying out on a meeting day

# Penalties in cents, used only to rank options (they're never charged).
PENALTY_CONNECTION = 12000
PENALTY_EARLY = 10000
PENALTY_LATE = 6000
PENALTY_SEAT = 4000
PENALTY_OTHER_AIRLINE = 3000  # prefer airlines where the traveler earns miles
# A traveler's time is worth something too: each mile between the hotel and the meeting
# counts as $15 per meeting day, so a far-off cheap hotel doesn't always win.
PENALTY_TIME_PER_MILE = 1500

RIDE_BASE_CENTS, RIDE_PER_MILE_CENTS = 600, 220
CAR_PER_DAY_CENTS, PARKING_PER_NIGHT_CENTS = 6000, 2500
HOME_AIRPORT_RIDE_CENTS = 4800


@dataclass
class Prefs:
    seat: str = "aisle"
    exit_row: bool = False
    avoid_middle: bool = True
    cabin_position: str = "any"
    loyalty_airlines: tuple[str, ...] = ()  # airlines with a saved frequent flyer number


@dataclass
class Leg:
    flight: Flight
    fare_cents: int
    seat: str
    seat_type: str


@dataclass
class Stay:
    hotel: Hotel
    city: str
    check_in: date
    check_out: date
    nights: int
    hotel_cents: int
    ground: str  # rides or car
    ground_cents: int
    why: str


@dataclass
class Plan:
    legs: list[Leg]
    stays: list[Stay]
    home_rides_cents: int
    fare_type: str
    notes: list[str] = field(default_factory=list)

    @property
    def flights_cents(self) -> int:
        return sum(leg.fare_cents for leg in self.legs)

    @property
    def total_cents(self) -> int:
        return self.flights_cents + sum(s.hotel_cents + s.ground_cents for s in self.stays) + self.home_rides_cents


def _clock(minutes: int) -> str:
    day_shift = ""
    if minutes >= 24 * 60:
        minutes -= 24 * 60
        day_shift = " (+1 day)"
    h, m = divmod(minutes, 60)
    return f"{(h - 1) % 12 + 1}:{m:02d} {'AM' if h < 12 else 'PM'}{day_shift}"


def _seat_for(f: Flight, prefs: Prefs) -> tuple[str, str]:
    wanted = prefs.seat if prefs.seat in ("window", "aisle") else None
    if wanted and wanted in f.seats:
        kind = wanted
    else:
        kind = next((k for k in ("aisle", "window") if k in f.seats), "middle")
    seed = sum(map(ord, f.number))
    row = 14 if (prefs.exit_row and f.exit_row) else (seed % 8 + 5 if prefs.cabin_position == "front" else seed % 15 + 16)
    letter = {"window": "A", "aisle": "C", "middle": "B"}[kind]
    return f"{row}{letter}", kind


def _pick_flight(options: list[Flight], prefs: Prefs, fare: str, earliest: int, label: str,
                 notes: list[str]) -> Leg:
    def allowed(f: Flight) -> bool:
        if f.depart < earliest:
            return False
        if prefs.avoid_middle and f.seats == frozenset({"middle"}):
            return False
        if f.refundable is not None:  # a real offer: use its actual fare rules
            if fare == "refundable" and not f.refundable:
                return False
            if fare == "changeable" and not (f.changeable or f.refundable):
                return False
        elif fare == "refundable" and f.budget:
            return False  # budget airlines don't sell refundable fares
        return True

    def score(f: Flight) -> int:
        s = f.price_cents
        s += PENALTY_CONNECTION * f.stops
        s += PENALTY_EARLY if f.depart < EARLIEST_GOOD_DEPARTURE else 0
        s += PENALTY_LATE if f.arrive > LATEST_GOOD_ARRIVAL else 0
        if prefs.seat in ("window", "aisle") and prefs.seat not in f.seats:
            s += PENALTY_SEAT
        if prefs.loyalty_airlines and f.airline not in prefs.loyalty_airlines:
            s += PENALTY_OTHER_AIRLINE
        return s

    usable = [f for f in options if allowed(f)]
    good = [f for f in usable if not f.budget] or usable  # budget airlines only if nothing else
    if not good:
        raise ValueError(f"No flights for {label} match your settings and fare choice.")
    best = min(good, key=lambda f: (score(f), f.depart))

    cheapest = min((f for f in options if f.depart >= earliest), key=lambda f: f.price_cents)
    if cheapest is not best and cheapest.price_cents < best.price_cents:
        saved = (best.price_cents - cheapest.price_cents) // 100
        reasons = []
        if cheapest.depart < EARLIEST_GOOD_DEPARTURE:
            reasons.append(f"leaves at {_clock(cheapest.depart)}")
        if cheapest.budget:
            reasons.append(f"is on {cheapest.airline}")
        if cheapest.stops:
            reasons.append("has a connection")
        if cheapest.seats == frozenset({"middle"}):
            reasons.append("only has middle seats left")
        if reasons:
            notes.append(f"{label}: skipped a ${saved} cheaper flight that " + " and ".join(reasons) + ".")

    seat, kind = _seat_for(best, prefs)
    # Real offers already have the fare's price; simulated ones are priced by fare type.
    fare_cents = best.price_cents if best.refundable is not None else int(best.price_cents * FARE_MULTIPLIER[fare])
    return Leg(flight=best, fare_cents=fare_cents, seat=seat, seat_type=kind)


def _stay_score(stay: Stay, meeting_days: int) -> int:
    return stay.hotel_cents + stay.ground_cents + int(PENALTY_TIME_PER_MILE * stay.hotel.miles_to_center * meeting_days)


def _pick_stay(hotels: list[Hotel], city: str, check_in: date, check_out: date, meeting_days: int) -> Stay:
    nights = (check_out - check_in).days
    cap = HOTEL_NIGHTLY_CAP_CENTS[city]
    best: Stay | None = None
    for h in hotels:
        if h.nightly_cents > cap:
            continue
        airport_rides = 2 * (RIDE_BASE_CENTS + int(RIDE_PER_MILE_CENTS * h.miles_to_airport))
        meeting_rides = 0 if h.miles_to_center < 1 else meeting_days * 2 * (
            RIDE_BASE_CENTS + int(RIDE_PER_MILE_CENTS * h.miles_to_center))
        rides = airport_rides + meeting_rides
        car = CAR_PER_DAY_CENTS * max(nights, 1) + PARKING_PER_NIGHT_CENTS * nights
        ground, ground_cents = ("car", car) if car < rides else ("rides", rides)
        stay = Stay(h, city, check_in, check_out, nights, h.nightly_cents * nights, ground, ground_cents, "")
        if best is None or _stay_score(stay, meeting_days) < _stay_score(best, meeting_days):
            best = stay
    if best is None:
        raise ValueError(f"No hotel in {city} fits the policy limit.")
    closest = min(hotels, key=lambda h: h.miles_to_center)
    if best.hotel is closest:
        best.why = "Walking distance to your meeting, which beats a cheaper hotel once rides and time are counted."
    else:
        saved = (closest.nightly_cents - best.hotel.nightly_cents) * nights // 100
        best.why = (f"{best.hotel.miles_to_center:g} miles from your meeting and ${saved} less than staying "
                    f"downtown, even after {'the car' if best.ground == 'car' else 'rides'}.")
    return best


def build_plan(req: TripRequest, inventory: Inventory, prefs: Prefs, fare: FareType = "cheapest") -> Plan:
    notes: list[str] = []
    legs: list[Leg] = []
    stays: list[Stay] = []
    places = [req.home] + [s.city for s in req.stops] + [req.home]
    last_meeting = req.stops[-1].meeting_date
    return_day = req.return_date or last_meeting + timedelta(days=1)

    # Fly in the day before each meeting. If that's the previous meeting's day,
    # fly that evening instead.
    fly_days: list[tuple[date, int]] = []
    for i, stop in enumerate(req.stops):
        day = stop.meeting_date - timedelta(days=1)
        earliest = 0
        if i > 0 and day <= req.stops[i - 1].meeting_date:
            day, earliest = req.stops[i - 1].meeting_date, EVENING_AFTER_MEETING
        fly_days.append((day, earliest))
    fly_days.append((return_day, EVENING_AFTER_MEETING if return_day == last_meeting else 0))

    for i, (day, earliest) in enumerate(fly_days):
        a, b = places[i], places[i + 1]
        label = f"{day.strftime('%a')} {AIRPORTS[a]} → {AIRPORTS[b]}"
        legs.append(_pick_flight(inventory.flights(a, b, day), prefs, fare, earliest, label, notes))

    for i, stop in enumerate(req.stops):
        check_in, check_out = fly_days[i][0], fly_days[i + 1][0]
        stays.append(_pick_stay(inventory.hotels(stop.city), stop.city, check_in, check_out, meeting_days=1))

    return Plan(legs=legs, stays=stays, home_rides_cents=2 * HOME_AIRPORT_RIDE_CENTS, fare_type=fare, notes=notes)


def describe(plan: Plan) -> dict:
    """The plan as plain data for the web app."""
    nonstop = all(leg.flight.stops == 0 for leg in plan.legs)
    airlines = sorted({leg.flight.airline for leg in plan.legs})
    items = [{
        "kind": "flights",
        "label": " · ".join(airlines) + " · " + " → ".join([plan.legs[0].flight.origin] + [leg.flight.dest for leg in plan.legs]),
        "detail": f"{len(plan.legs)} {'nonstops' if nonstop else 'flights'}, {FARE_LABEL[plan.fare_type].lower()}",
        "price_cents": plan.flights_cents,
        "more": [
            [f"{leg.flight.day.strftime('%a')} · {leg.flight.origin} → {leg.flight.dest}",
             f"{_clock(leg.flight.depart)} → {_clock(leg.flight.arrive)}\n"
             f"{leg.flight.airline} {leg.flight.flight_no} · Seat {leg.seat} ({leg.seat_type})"
             + (" · 1 stop" if leg.flight.stops else "")]
            for leg in plan.legs
        ] + [["Fare", FARE_LABEL[plan.fare_type]]],
    }]
    for s in plan.stays:
        items.append({
            "kind": "hotel",
            "label": f"{s.hotel.name} · {s.nights} night{'s' if s.nights != 1 else ''}",
            "detail": f"{s.hotel.address} · {'rental car' if s.ground == 'car' else 'rides'} included",
            "price_cents": s.hotel_cents + s.ground_cents,
            "more": [
                ["Check-in", s.check_in.strftime("%a %b %-d, 3 PM")],
                ["Check-out", s.check_out.strftime("%a %b %-d, 11 AM")],
                ["Hotel", f"${s.hotel.nightly_cents // 100}/night (limit ${HOTEL_NIGHTLY_CAP_CENTS[s.city] // 100})"],
                ["Getting around", f"{'Rental car and parking' if s.ground == 'car' else 'Rides'}: ${s.ground_cents // 100}"],
                ["Why this hotel", s.why],
            ],
        })
    items.append({
        "kind": "rides",
        "label": f"Rides to and from {plan.legs[0].flight.origin}",
        "detail": "Estimated",
        "price_cents": plan.home_rides_cents,
        "more": [["Receipts", "Added to your report automatically"]],
    })
    sources = {leg.flight.source for leg in plan.legs}
    currencies = {leg.flight.currency for leg in plan.legs}
    return {
        "items": items, "total_cents": plan.total_cents, "notes": plan.notes, "fare_type": plan.fare_type,
        "flight_source": " and ".join(sorted(sources)),
        "currency_note": "" if currencies == {"USD"} else "Duffel priced some flights in " + ", ".join(sorted(currencies)) + ".",
        "bookable": all(leg.flight.offer_id for leg in plan.legs),
        "legs": [
            {"offer_id": leg.flight.offer_id, "label": f"{leg.flight.origin} → {leg.flight.dest}",
             "day": leg.flight.day.isoformat(), "flight": f"{leg.flight.airline} {leg.flight.flight_no}",
             "fare_cents": leg.fare_cents, "currency": leg.flight.currency, "seat": leg.seat}
            for leg in plan.legs
        ],
    }
