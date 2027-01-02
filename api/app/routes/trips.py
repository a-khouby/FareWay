"""Trip planning: read a typed request (AI), then build a plan (regular code)."""

import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import TravelerPreference, TravelerProgram
from app.routes.preferences import _demo_traveler, _ensure_table
from app.models import Expense, Trip
from app.routes.profile import passenger_details
from app.trips.duffel import DuffelError, DuffelInventory, get_duffel_inventory
from app.trips.inventory import SimulatedInventory
from app.trips.places import AIRPORTS
from app.trips.planner import Prefs, build_plan, describe
from app.trips.request import ParseResult, TripReader, TripRequest, build_prompt, get_trip_reader, to_request

router = APIRouter(prefix="/api/trips", tags=["Trips"])
logger = logging.getLogger("fareway")
inventory = SimulatedInventory()

# Frequent flyer program -> airline name used by the flight inventory.
LOYALTY_AIRLINE = {
    "united": "United", "delta": "Delta", "american": "American",
    "alaska": "Alaska", "southwest": "Southwest", "jetblue": "JetBlue",
}


class ParseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=600)
    today: date | None = None  # lets the demo plan around its 2026 data


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: TripRequest
    fare_type: Literal["cheapest", "changeable", "refundable"] = "cheapest"


@router.get("/setup")
def setup(
    reader: TripReader | None = Depends(get_trip_reader),
    duffel: DuffelInventory | None = Depends(get_duffel_inventory),
) -> dict:
    return {"cities": list(AIRPORTS), "airports": AIRPORTS, "ai_reading": reader is not None,
            "live_flights": duffel is not None}


@router.post("/parse")
def parse_trip(body: ParseIn, reader: TripReader | None = Depends(get_trip_reader)) -> ParseResult:
    if reader is None:
        raise HTTPException(status_code=503, detail="Reading typed trips needs an Anthropic API key. Use the form instead.")
    home = "San Francisco"
    try:
        raw = reader.parse(build_prompt(body.today or date.today(), home), body.text)
    except Exception:
        logger.exception("trip parse failed")
        raise HTTPException(status_code=502, detail="Couldn't read that right now. Try again, or use the form.")
    return to_request(raw if isinstance(raw, dict) else {}, home)


@router.post("/plan")
def plan_trip(
    body: PlanIn,
    db: Session = Depends(get_db),
    duffel: DuffelInventory | None = Depends(get_duffel_inventory),
) -> dict:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    saved = db.scalar(select(TravelerPreference).where(TravelerPreference.employee_id == traveler.id))
    prefs = Prefs() if saved is None else Prefs(
        seat=saved.seat, exit_row=saved.exit_row, avoid_middle=saved.avoid_middle, cabin_position=saved.cabin_position
    )
    TravelerProgram.__table__.create(bind=db.get_bind(), checkfirst=True)
    programs = db.scalars(select(TravelerProgram.program).where(
        TravelerProgram.employee_id == traveler.id, TravelerProgram.kind == "frequent_flyer"))
    prefs.loyalty_airlines = tuple(LOYALTY_AIRLINE[p] for p in programs if p in LOYALTY_AIRLINE)
    fallback_note = None
    try:
        plan = build_plan(body.request, duffel or inventory, prefs, body.fare_type)
    except DuffelError as exc:
        # Duffel is down or unhappy: still give a plan, from the test inventory, and say so.
        fallback_note = f"Live test flights weren't available ({exc}) Showing the built-in test inventory instead."
        try:
            plan = build_plan(body.request, inventory, prefs, body.fare_type)
        except ValueError as exc2:
            raise HTTPException(status_code=422, detail=str(exc2)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    out = describe(plan)
    if fallback_note:
        out["notes"].insert(0, fallback_note)
    out["preferences"] = {
        "seat": prefs.seat, "exit_row": prefs.exit_row, "avoid_middle": prefs.avoid_middle,
        "loyalty_airlines": list(prefs.loyalty_airlines),
    }
    return out


class BookLeg(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offer_id: str = Field(pattern=r"^off_[A-Za-z0-9]{10,40}$")
    fare_cents: int = Field(gt=0)


class BookIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: TripRequest
    legs: list[BookLeg] = Field(min_length=1, max_length=5)
    confirm: Literal[True]  # the traveler clicked "Yes, book it"


PRICE_TOLERANCE = 1.05  # refuse if a price rose more than 5% since the plan was shown


@router.post("/book")
def book_trip(
    body: BookIn,
    db: Session = Depends(get_db),
    duffel: DuffelInventory | None = Depends(get_duffel_inventory),
) -> dict:
    if duffel is None:
        raise HTTPException(status_code=503, detail="Booking needs a Duffel test token in your .env file.")
    passenger = passenger_details(db)
    if passenger is None:
        raise HTTPException(status_code=422, detail="Add your traveler details in Settings before booking.")
    traveler = _demo_traveler(db)

    # Check every price first, so nothing is booked if one flight changed.
    offers = []
    for leg in body.legs:
        try:
            offer = duffel.client.get_offer(leg.offer_id)
        except DuffelError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        now_cents = round(float(offer["total_amount"]) * 100)
        if now_cents > leg.fare_cents * PRICE_TOLERANCE:
            raise HTTPException(status_code=409, detail="A flight's price went up since the plan was built. "
                                "Build the plan again to see the new price.")
        offers.append(offer)

    bookings = []
    for offer in offers:
        pax = {**passenger, "id": offer["passengers"][0]["id"]}
        segments = offer["slices"][0]["segments"]
        try:
            order = duffel.client.create_order(offer, pax)
        except DuffelError as exc:
            done = ", ".join(b["booking_reference"] for b in bookings) or "none"
            raise HTTPException(status_code=502, detail=f"{exc} Flights already booked: {done}.") from None
        bookings.append({
            "booking_reference": order.get("booking_reference", ""),
            "order_id": order.get("id", ""),
            "amount_cents": round(float(order.get("total_amount", offer["total_amount"])) * 100),
            "currency": order.get("total_currency", offer["total_currency"]),
            "route": f"{segments[0]['origin']['iata_code']} → {segments[-1]['destination']['iata_code']}",
            "day": segments[0]["departing_at"][:10],
            "airline": (offer.get("owner") or {}).get("name", ""),
        })

    # Record the trip and put each ticket on the expense report, with its booking as the receipt.
    req = body.request
    start = date.fromisoformat(bookings[0]["day"])
    end = date.fromisoformat(bookings[-1]["day"])
    trip = Trip(company_id=traveler.company_id, employee_id=traveler.id, purpose="Booked in FareWay",
                cities=",".join(s.city for s in req.stops), start_date=start, end_date=end)
    db.add(trip)
    db.flush()
    for b in bookings:
        db.add(Expense(
            company_id=traveler.company_id, employee_id=traveler.id, trip_id=trip.id,
            date=date.fromisoformat(b["day"]), merchant=b["airline"] or "Airline", category="airfare",
            amount_cents=b["amount_cents"], city=req.home, has_receipt=True,
            memo=f"{b['route']} · booking {b['booking_reference']}"
                 + ("" if b["currency"] == "USD" else f" · billed in {b['currency']}"),
            payment_method="company_card",
        ))
    db.commit()
    return {"trip_id": trip.id, "bookings": bookings}
