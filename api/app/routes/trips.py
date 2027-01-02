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
def setup(reader: TripReader | None = Depends(get_trip_reader)) -> dict:
    return {"cities": list(AIRPORTS), "airports": AIRPORTS, "ai_reading": reader is not None}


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
def plan_trip(body: PlanIn, db: Session = Depends(get_db)) -> dict:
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
    try:
        plan = build_plan(body.request, inventory, prefs, body.fare_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    out = describe(plan)
    out["preferences"] = {
        "seat": prefs.seat, "exit_row": prefs.exit_row, "avoid_middle": prefs.avoid_middle,
        "loyalty_airlines": list(prefs.loyalty_airlines),
    }
    return out
