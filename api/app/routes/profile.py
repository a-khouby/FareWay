"""The traveler's ticketing details (legal name, date of birth, phone), needed to book flights.

Date of birth and phone are encrypted at rest and never sent back in full.
"""

import re
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crypto import decrypt, encrypt, last4
from app.db import get_db
from app.models import TravelerProfile
from app.routes.preferences import _demo_traveler

router = APIRouter(prefix="/api/profile", tags=["Traveler profile"])

_NAME = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ' -]{1,40}$")
_PHONE = re.compile(r"^\+[1-9]\d{7,14}$")
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Literal["mr", "ms", "mrs", "miss", "dr"]
    given_name: str
    family_name: str
    gender: Literal["m", "f"]
    born_on: date
    phone_number: str
    email: str

    @field_validator("given_name", "family_name")
    @classmethod
    def name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not _NAME.fullmatch(v):
            raise ValueError("Use your name exactly as on your ID: letters, spaces, hyphens, or apostrophes.")
        return v

    @field_validator("phone_number")
    @classmethod
    def phone(cls, v: str) -> str:
        v = re.sub(r"[\s().-]", "", v)
        if not v.startswith("+"):
            v = "+1" + v  # assume a US number if no country code
        if not _PHONE.fullmatch(v):
            raise ValueError("Enter a phone number with area code, like +1 415 555 0123.")
        return v

    @field_validator("email")
    @classmethod
    def email_ok(cls, v: str) -> str:
        v = v.strip()
        if not _EMAIL.fullmatch(v):
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("born_on")
    @classmethod
    def adult(cls, v: date) -> date:
        today = date.today()
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < 18 or age > 120:
            raise ValueError("Travelers booking for work need to be 18 or older.")
        return v


class ProfileOut(BaseModel):
    complete: bool
    title: str = ""
    given_name: str = ""
    family_name: str = ""
    gender: str = ""
    email: str = ""
    phone_last4: str = ""
    born_on_saved: bool = False


def _row(db: Session) -> tuple[int, TravelerProfile | None]:
    TravelerProfile.__table__.create(bind=db.get_bind(), checkfirst=True)
    traveler = _demo_traveler(db)
    return traveler.id, db.scalar(select(TravelerProfile).where(TravelerProfile.employee_id == traveler.id))


def _out(p: TravelerProfile | None) -> ProfileOut:
    if p is None:
        return ProfileOut(complete=False)
    return ProfileOut(complete=True, title=p.title, given_name=p.given_name, family_name=p.family_name,
                      gender=p.gender, email=p.email, phone_last4=p.phone_last4, born_on_saved=True)


def passenger_details(db: Session) -> dict | None:
    """Full details for an airline booking, decrypted only at the moment of booking."""
    _, p = _row(db)
    if p is None:
        return None
    return {
        "title": p.title, "given_name": p.given_name, "family_name": p.family_name, "gender": p.gender,
        "born_on": decrypt(p.born_on_encrypted), "phone_number": decrypt(p.phone_encrypted), "email": p.email,
    }


@router.get("")
def get_profile(db: Session = Depends(get_db)) -> ProfileOut:
    return _out(_row(db)[1])


@router.put("")
def save_profile(body: ProfileIn, db: Session = Depends(get_db)) -> ProfileOut:
    employee_id, p = _row(db)
    if p is None:
        p = TravelerProfile(employee_id=employee_id)
        db.add(p)
    p.title, p.given_name, p.family_name, p.gender, p.email = (
        body.title, body.given_name, body.family_name, body.gender, body.email)
    p.born_on_encrypted = encrypt(body.born_on.isoformat())
    p.phone_encrypted = encrypt(body.phone_number)
    p.phone_last4 = last4(body.phone_number)
    p.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _out(p)
