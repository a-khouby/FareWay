"""TSA PreCheck, CLEAR, and frequent flyer numbers for the signed-in traveler.

Saved now, used for bookings in a later phase. Numbers are encrypted at rest and only
ever come back masked (last 4 characters). Until sign-in arrives (phase 2), this uses
the demo company's first traveler.
"""

import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crypto import encrypt, last4
from app.db import get_db
from app.models import TravelerProgram
from app.routes.preferences import _demo_traveler

router = APIRouter(prefix="/api/travel-programs", tags=["Travel programs"])

AIRLINE_PROGRAMS = {
    "united": "United MileagePlus",
    "delta": "Delta SkyMiles",
    "american": "American AAdvantage",
    "alaska": "Alaska Airlines",
    "southwest": "Southwest Rapid Rewards",
    "jetblue": "JetBlue TrueBlue",
}
MAX_FREQUENT_FLYER = 10

_KTN = re.compile(r"^[A-Z0-9]{8,10}$")
_FF = re.compile(r"^[A-Z0-9]{5,20}$")


def _clean(value: str) -> str:
    # People paste numbers with spaces or dashes; store just letters and digits.
    return re.sub(r"[\s-]", "", value).upper()


class KnownTravelerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: str

    @field_validator("number")
    @classmethod
    def check(cls, v: str) -> str:
        v = _clean(v)
        if not _KTN.fullmatch(v):
            raise ValueError("A Known Traveler Number is 8 to 10 letters or digits.")
        return v


class ClearIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class FrequentFlyerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    program: Literal["united", "delta", "american", "alaska", "southwest", "jetblue"]
    number: str

    @field_validator("number")
    @classmethod
    def check(cls, v: str) -> str:
        v = _clean(v)
        if not _FF.fullmatch(v):
            raise ValueError("A frequent flyer number is 5 to 20 letters or digits.")
        return v


class Masked(BaseModel):
    last4: str


class FrequentFlyerOut(BaseModel):
    id: int
    program: str
    program_name: str
    last4: str


class ProgramsOut(BaseModel):
    known_traveler: Masked | None
    has_clear: bool
    frequent_flyer: list[FrequentFlyerOut]
    programs: dict[str, str]


def _rows(db: Session, employee_id: int) -> list[TravelerProgram]:
    TravelerProgram.__table__.create(bind=db.get_bind(), checkfirst=True)
    return list(db.scalars(
        select(TravelerProgram).where(TravelerProgram.employee_id == employee_id).order_by(TravelerProgram.id)
    ))


def _summary(db: Session, employee_id: int) -> ProgramsOut:
    rows = _rows(db, employee_id)
    ktn = next((r for r in rows if r.kind == "known_traveler"), None)
    return ProgramsOut(
        known_traveler=Masked(last4=ktn.number_last4) if ktn and ktn.number_last4 else None,
        has_clear=any(r.kind == "clear" for r in rows),
        frequent_flyer=[
            FrequentFlyerOut(
                id=r.id, program=r.program, program_name=AIRLINE_PROGRAMS.get(r.program, r.program),
                last4=r.number_last4 or "",
            )
            for r in rows if r.kind == "frequent_flyer"
        ],
        programs=AIRLINE_PROGRAMS,
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.get("")
def get_programs(db: Session = Depends(get_db)) -> ProgramsOut:
    return _summary(db, _demo_traveler(db).id)


@router.put("/known-traveler")
def save_known_traveler(body: KnownTravelerIn, db: Session = Depends(get_db)) -> ProgramsOut:
    traveler = _demo_traveler(db)
    rows = _rows(db, traveler.id)
    row = next((r for r in rows if r.kind == "known_traveler"), None)
    if row is None:
        row = TravelerProgram(employee_id=traveler.id, kind="known_traveler", program="tsa_precheck")
        db.add(row)
    row.number_encrypted = encrypt(body.number)
    row.number_last4 = last4(body.number)
    row.updated_at = _now()
    db.commit()
    return _summary(db, traveler.id)


@router.delete("/known-traveler")
def delete_known_traveler(db: Session = Depends(get_db)) -> ProgramsOut:
    traveler = _demo_traveler(db)
    for r in _rows(db, traveler.id):
        if r.kind == "known_traveler":
            db.delete(r)
    db.commit()
    return _summary(db, traveler.id)


@router.put("/clear")
def save_clear(body: ClearIn, db: Session = Depends(get_db)) -> ProgramsOut:
    traveler = _demo_traveler(db)
    rows = [r for r in _rows(db, traveler.id) if r.kind == "clear"]
    if body.enabled and not rows:
        db.add(TravelerProgram(employee_id=traveler.id, kind="clear", program="clear", updated_at=_now()))
    if not body.enabled:
        for r in rows:
            db.delete(r)
    db.commit()
    return _summary(db, traveler.id)


@router.post("/frequent-flyer")
def add_frequent_flyer(body: FrequentFlyerIn, db: Session = Depends(get_db)) -> ProgramsOut:
    traveler = _demo_traveler(db)
    rows = [r for r in _rows(db, traveler.id) if r.kind == "frequent_flyer"]
    existing = next((r for r in rows if r.program == body.program), None)
    if existing is None:
        if len(rows) >= MAX_FREQUENT_FLYER:
            raise HTTPException(status_code=422, detail="You can save up to 10 frequent flyer programs.")
        existing = TravelerProgram(employee_id=traveler.id, kind="frequent_flyer", program=body.program)
        db.add(existing)
    # One number per airline program: saving again replaces it.
    existing.number_encrypted = encrypt(body.number)
    existing.number_last4 = last4(body.number)
    existing.updated_at = _now()
    db.commit()
    return _summary(db, traveler.id)


@router.delete("/frequent-flyer/{program_id}")
def delete_frequent_flyer(
    program_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)
) -> ProgramsOut:
    traveler = _demo_traveler(db)
    row = next(
        (r for r in _rows(db, traveler.id) if r.kind == "frequent_flyer" and r.id == program_id), None
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Frequent flyer number not found.")
    db.delete(row)
    db.commit()
    return _summary(db, traveler.id)
