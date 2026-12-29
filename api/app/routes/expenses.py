"""Endpoints for the dashboard: a spending summary and the latest expenses.

Until sign-in arrives (phase 2), everything is shown for the demo company.
Every query is still filtered by company, so adding real users later only means
swapping DEMO_COMPANY_ID for the signed-in user's company.
"""

from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Company, Employee, Expense, Trip

router = APIRouter(prefix="/api")

DEMO_COMPANY_ID = 1


class CategoryTotal(BaseModel):
    category: str
    amount_cents: int


class MonthTotal(BaseModel):
    month: int
    amount_cents: int


class Summary(BaseModel):
    company: str
    year: int
    total_cents: int
    trip_count: int
    expense_count: int
    traveler_count: int
    by_category: list[CategoryTotal]
    by_month: list[MonthTotal]


class ExpenseOut(BaseModel):
    id: int
    date: date
    employee: str
    merchant: str
    category: str
    city: str
    amount_cents: int
    has_receipt: bool


@router.get("/summary", response_model=Summary)
def summary(year: int = Query(2026, ge=2000, le=2100), db: Session = Depends(get_db)) -> Summary:
    company = db.get(Company, DEMO_COMPANY_ID)
    in_year = (
        Expense.company_id == DEMO_COMPANY_ID,
        Expense.date >= date(year, 1, 1),
        Expense.date <= date(year, 12, 31),
    )

    total = db.scalar(select(func.coalesce(func.sum(Expense.amount_cents), 0)).where(*in_year))
    expense_count = db.scalar(select(func.count()).select_from(Expense).where(*in_year))
    trip_count = db.scalar(
        select(func.count()).select_from(Trip).where(
            Trip.company_id == DEMO_COMPANY_ID,
            Trip.start_date >= date(year, 1, 1),
            Trip.start_date <= date(year, 12, 31),
        )
    )
    traveler_count = db.scalar(
        select(func.count(func.distinct(Trip.employee_id))).where(Trip.company_id == DEMO_COMPANY_ID)
    )
    categories = db.execute(
        select(Expense.category, func.sum(Expense.amount_cents))
        .where(*in_year)
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount_cents).desc())
    ).all()

    # Month totals are added up in Python so this works on any database.
    months = [0] * 12
    for day, cents in db.execute(select(Expense.date, Expense.amount_cents).where(*in_year)):
        months[day.month - 1] += cents

    return Summary(
        company=company.name if company else "No data loaded",
        year=year,
        total_cents=total or 0,
        trip_count=trip_count or 0,
        expense_count=expense_count or 0,
        traveler_count=traveler_count or 0,
        by_category=[CategoryTotal(category=c, amount_cents=a) for c, a in categories],
        by_month=[MonthTotal(month=i + 1, amount_cents=m) for i, m in enumerate(months)],
    )


@router.get("/expenses", response_model=list[ExpenseOut])
def recent_expenses(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
) -> list[ExpenseOut]:
    rows = db.execute(
        select(Expense, Employee.name)
        .join(Employee, Employee.id == Expense.employee_id)
        .where(Expense.company_id == DEMO_COMPANY_ID)
        .order_by(Expense.date.desc(), Expense.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        ExpenseOut(
            id=e.id,
            date=e.date,
            employee=name,
            merchant=e.merchant,
            category=e.category,
            city=e.city,
            amount_cents=e.amount_cents,
            has_receipt=e.has_receipt,
        )
        for e, name in rows
    ]
