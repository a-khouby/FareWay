"""Database tables, written as Python classes (SQLAlchemy ORM).

Money is stored as whole cents (integers) so there are never rounding errors.
"""

import datetime as _dt
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    home_city: Mapped[str] = mapped_column(String(60))

    employees: Mapped[list["Employee"]] = relationship(back_populates="company")


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    # traveler, travel_booker, manager, finance_admin, owner
    role: Mapped[str] = mapped_column(String(30))
    department: Mapped[str] = mapped_column(String(60))
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    home_city: Mapped[str] = mapped_column(String(60))

    company: Mapped[Company] = relationship(back_populates="employees")


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(200))
    cities: Mapped[str] = mapped_column(String(200))  # comma-separated, in visit order
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("trips.id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    merchant: Mapped[str] = mapped_column(String(120))
    # airfare, lodging, ground, meals, client_entertainment, car_rental, other
    category: Mapped[str] = mapped_column(String(40))
    amount_cents: Mapped[int] = mapped_column(Integer)
    city: Mapped[str] = mapped_column(String(60))
    has_receipt: Mapped[bool] = mapped_column(Boolean)
    memo: Mapped[str] = mapped_column(String(300), default="")
    payment_method: Mapped[str] = mapped_column(String(30))  # company_card or personal_card


class AIReview(Base):
    """A saved AI second opinion on one expense, so we never pay for the same review twice."""

    __tablename__ = "ai_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"), unique=True, index=True)
    verdict: Mapped[str] = mapped_column(String(30))  # likely_business, likely_personal, needs_more_info
    confidence: Mapped[str] = mapped_column(String(10))  # low, medium, high
    reason: Mapped[str] = mapped_column(String(300))
    model: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TravelerPreference(Base):
    """A traveler's saved booking preferences. The trip planner reads these for every plan."""

    __tablename__ = "traveler_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), unique=True, index=True)
    seat: Mapped[str] = mapped_column(String(20), default="aisle")  # window, aisle, no_preference
    exit_row: Mapped[bool] = mapped_column(Boolean, default=False)
    avoid_middle: Mapped[bool] = mapped_column(Boolean, default=True)
    cabin_position: Mapped[str] = mapped_column(String(20), default="any")  # front, any
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TravelerProgram(Base):
    """A traveler's programs: TSA PreCheck (Known Traveler Number), CLEAR, frequent flyer.

    Numbers are stored encrypted (see app/crypto.py). Only the last 4 characters are
    kept in plain text, so the app can show which number is saved without revealing it.
    """

    __tablename__ = "traveler_programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # known_traveler, clear, frequent_flyer
    program: Mapped[str] = mapped_column(String(40), default="")  # airline program for frequent_flyer
    number_encrypted: Mapped[str | None] = mapped_column(String(500))
    number_last4: Mapped[str | None] = mapped_column(String(4))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExpenseDraft(Base):
    """An expense that came in from a receipt photo or a spreadsheet row, waiting for the
    traveler to check it. Confirming it creates a real Expense."""

    __tablename__ = "expense_drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    source: Mapped[str] = mapped_column(String(20))  # photo, spreadsheet
    original_name: Mapped[str] = mapped_column(String(200), default="")
    file_name: Mapped[str | None] = mapped_column(String(100))  # original file, random name on disk
    content_type: Mapped[str | None] = mapped_column(String(50))
    preview_name: Mapped[str | None] = mapped_column(String(100))  # JPEG preview for HEIC and PDF
    preview_type: Mapped[str | None] = mapped_column(String(50))
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default="needs_review")  # needs_review, confirmed
    flags: Mapped[str] = mapped_column(String(500), default="")  # comma-separated: duplicate, blurry, unreadable, ...
    flag_note: Mapped[str] = mapped_column(String(300), default="")
    merchant: Mapped[str] = mapped_column(String(120), default="")
    date: Mapped[_dt.date | None] = mapped_column(Date)
    amount_cents: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(String(40), default="")
    city: Mapped[str] = mapped_column(String(60), default="")
    memo: Mapped[str] = mapped_column(String(300), default="")
    expense_id: Mapped[int | None] = mapped_column(ForeignKey("expenses.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TravelerProfile(Base):
    """The traveler's details airlines need to issue a ticket, exactly as on their ID.

    Date of birth and phone number are encrypted (see app/crypto.py).
    """

    __tablename__ = "traveler_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(10))  # mr, ms, mrs, miss, dr
    given_name: Mapped[str] = mapped_column(String(60))
    family_name: Mapped[str] = mapped_column(String(60))
    gender: Mapped[str] = mapped_column(String(1))  # m, f (what airlines accept today)
    born_on_encrypted: Mapped[str] = mapped_column(String(500))
    phone_encrypted: Mapped[str] = mapped_column(String(500))
    phone_last4: Mapped[str] = mapped_column(String(4))
    email: Mapped[str] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PlantedIssue(Base):
    """The answer key: problems the generator planted on purpose.

    The expense checker never reads this table. It's only used to score how well
    the checker finds the planted problems.
    """

    __tablename__ = "planted_issues"

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"), index=True)
    issue_type: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(String(300))
