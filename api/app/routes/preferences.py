"""The signed-in traveler's booking preferences, like seat choice.

Until sign-in arrives (phase 2), this uses the demo company's first traveler.
"""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Employee, TravelerPreference
from app.routes.expenses import DEMO_COMPANY_ID

router = APIRouter(prefix="/api", tags=["Preferences"])


class Preferences(BaseModel):
    # Unknown fields are rejected, so nothing unexpected can be saved.
    model_config = ConfigDict(extra="forbid")

    seat: Literal["window", "aisle", "no_preference"] = "aisle"
    exit_row: bool = False
    avoid_middle: bool = True
    cabin_position: Literal["front", "any"] = "any"


class PreferencesOut(Preferences):
    traveler: str


def _demo_traveler(db: Session) -> Employee:
    traveler = db.scalar(
        select(Employee)
        .where(Employee.company_id == DEMO_COMPANY_ID, Employee.role == "traveler")
        .order_by(Employee.id)
    )
    if traveler is None:
        raise HTTPException(status_code=404, detail="No demo traveler. Load the demo company first.")
    return traveler


def _ensure_table(db: Session) -> None:
    # Make sure the table exists on databases seeded before this feature.
    TravelerPreference.__table__.create(bind=db.get_bind(), checkfirst=True)


@router.get("/preferences")
def get_preferences(db: Session = Depends(get_db)) -> PreferencesOut:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    saved = db.scalar(select(TravelerPreference).where(TravelerPreference.employee_id == traveler.id))
    prefs = Preferences() if saved is None else Preferences(
        seat=saved.seat, exit_row=saved.exit_row, avoid_middle=saved.avoid_middle,
        cabin_position=saved.cabin_position,
    )
    return PreferencesOut(traveler=traveler.name, **prefs.model_dump())


@router.put("/preferences")
def save_preferences(prefs: Preferences, db: Session = Depends(get_db)) -> PreferencesOut:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    saved = db.scalar(select(TravelerPreference).where(TravelerPreference.employee_id == traveler.id))
    if saved is None:
        saved = TravelerPreference(employee_id=traveler.id)
        db.add(saved)
    saved.seat = prefs.seat
    saved.exit_row = prefs.exit_row
    saved.avoid_middle = prefs.avoid_middle
    saved.cabin_position = prefs.cabin_position
    saved.updated_at = datetime.now(timezone.utc)
    db.commit()
    return PreferencesOut(traveler=traveler.name, **prefs.model_dump())
