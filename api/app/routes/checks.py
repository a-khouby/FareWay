"""Read-only checks for the phase-one demo company."""

from datetime import date
from itertools import groupby, islice

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.checks.engine import Finding, check_expenses
from app.db import get_db
from app.evaluation.scorecard import Scorecard, score
from app.models import Expense, PlantedIssue, Trip
from app.routes.expenses import DEMO_COMPANY_ID

router = APIRouter(prefix="/api", tags=["Expense checks"])


class CheckedExpense(BaseModel):
    id: int
    date: date
    merchant: str
    amount_cents: int
    category: str
    findings: list[Finding]


def _flagged(db: Session, target: Expense | None = None):
    # Keep a complete day together across database fetch boundaries.
    query = (
        select(Expense, Trip)
        .outerjoin(Trip, and_(
            Trip.id == Expense.trip_id,
            Trip.company_id == Expense.company_id,
            Trip.employee_id == Expense.employee_id,
        ))
        .where(Expense.company_id == DEMO_COMPANY_ID)
        .order_by(Expense.date.desc(), Expense.id.desc())
        .execution_options(yield_per=256)
    )
    if target is not None:
        query = query.where(
            Expense.employee_id == target.employee_id, Expense.date == target.date
        )
    with db.execute(query) as result:
        for _, group in groupby(result, key=lambda pair: pair[0].date):
            batch = list(group)
            findings = check_expenses(
                (row for row, _ in batch), (trip for _, trip in batch if trip is not None)
            )
            for row, _ in batch:
                if row.id in findings:
                    yield row, findings[row.id]


def _result(row: Expense, findings: list[Finding]) -> CheckedExpense:
    return CheckedExpense(
        id=row.id, date=row.date, merchant=row.merchant,
        amount_cents=row.amount_cents, category=row.category, findings=findings,
    )


@router.get("/expenses/flagged")
def flagged_expenses(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: Session = Depends(get_db),
) -> list[CheckedExpense]:
    page = islice(_flagged(db), offset, offset + limit)
    return [_result(row, issues) for row, issues in page]


@router.get("/expenses/{expense_id}/checks")
def expense_checks(
    expense_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)
) -> CheckedExpense:
    row = db.scalar(select(Expense).where(
        Expense.company_id == DEMO_COMPANY_ID, Expense.id == expense_id
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    matches = dict((item.id, issues) for item, issues in _flagged(db, row))
    return _result(row, matches.get(row.id, []))


@router.get("/scorecard")
def scorecard(db: Session = Depends(get_db)) -> Scorecard:
    findings = {row.id: issues for row, issues in _flagged(db)}
    labels = db.execute(
        select(PlantedIssue.expense_id, PlantedIssue.issue_type)
        .join(Expense, Expense.id == PlantedIssue.expense_id)
        .where(Expense.company_id == DEMO_COMPANY_ID)
    )
    return score(findings, ((i, kind) for i, kind in labels))
