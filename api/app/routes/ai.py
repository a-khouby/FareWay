"""Endpoints for the AI second opinion on expenses."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.review import AIClient, InvalidAIResponse, MODEL, get_ai_client, needs_ai_review, review_expense
from app.db import get_db
from app.models import AIReview, Expense, Trip
from app.routes.checks import _flagged
from app.routes.expenses import DEMO_COMPANY_ID

router = APIRouter(prefix="/api", tags=["AI review"])
logger = logging.getLogger("fareway")


class AIStatus(BaseModel):
    enabled: bool
    model: str | None


class AIReviewOut(BaseModel):
    expense_id: int
    verdict: str
    confidence: str
    reason: str
    model: str
    cached: bool


@router.get("/ai/status")
def ai_status(ai: AIClient | None = Depends(get_ai_client)) -> AIStatus:
    return AIStatus(enabled=ai is not None, model=ai.model if ai else None)


@router.post("/expenses/{expense_id}/ai-review")
def ai_review(
    expense_id: int = Path(ge=1, le=2_147_483_647),
    db: Session = Depends(get_db),
    ai: AIClient | None = Depends(get_ai_client),
) -> AIReviewOut:
    # Make sure the table exists on databases seeded before this feature.
    AIReview.__table__.create(bind=db.get_bind(), checkfirst=True)

    expense = db.scalar(
        select(Expense).where(Expense.company_id == DEMO_COMPANY_ID, Expense.id == expense_id)
    )
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")

    saved = db.scalar(select(AIReview).where(AIReview.expense_id == expense.id))
    if saved is not None:
        return _out(saved, cached=True)

    if ai is None:
        raise HTTPException(status_code=503, detail="AI review is not set up. Add ANTHROPIC_API_KEY to turn it on.")

    issue_types = {f.issue_type for row, findings in _flagged(db, expense) if row.id == expense.id for f in findings}
    if not needs_ai_review(expense, issue_types):
        raise HTTPException(
            status_code=422,
            detail="This expense doesn't need an AI review: the rules can judge it on their own.",
        )

    trip = None
    if expense.trip_id is not None:
        trip = db.scalar(
            select(Trip).where(
                Trip.id == expense.trip_id,
                Trip.company_id == expense.company_id,
                Trip.employee_id == expense.employee_id,
            )
        )

    try:
        verdict = review_expense(ai, expense, trip)
    except InvalidAIResponse:
        logger.warning("ai review returned an invalid answer expense=%s", expense.id)
        raise HTTPException(status_code=502, detail="The AI review didn't come back in a usable form. Try again.")
    except Exception:
        logger.exception("ai review failed expense=%s", expense.id)
        raise HTTPException(status_code=502, detail="The AI review isn't available right now. Try again.")

    saved = AIReview(
        expense_id=expense.id,
        verdict=verdict.verdict,
        confidence=verdict.confidence,
        reason=verdict.reason,
        model=verdict.model,
        created_at=datetime.now(timezone.utc),
    )
    db.add(saved)
    db.commit()
    return _out(saved, cached=False)


def _out(row: AIReview, cached: bool) -> AIReviewOut:
    return AIReviewOut(
        expense_id=row.expense_id,
        verdict=row.verdict,
        confidence=row.confidence,
        reason=row.reason,
        model=row.model or MODEL,
        cached=cached,
    )
