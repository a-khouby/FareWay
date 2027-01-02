"""Bulk upload: receipt photos and expense spreadsheets become draft expenses to check.

Flow: upload -> drafts (with flags like duplicate or blurry) -> traveler edits and confirms
-> real expenses. Until sign-in arrives (phase 2), drafts belong to the demo traveler.
"""

import logging
from datetime import date as date_type
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Path, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MAX_FILE_BYTES, MAX_UPLOAD_FILES
from app.db import get_db
from app.drafts import files
from app.drafts.reading import CATEGORIES, ReceiptReader, get_receipt_reader, parse_fields
from app.drafts.sheet import SheetError, read_sheet
from app.models import Employee, Expense, ExpenseDraft, Trip
from app.routes.preferences import _demo_traveler

router = APIRouter(prefix="/api/drafts", tags=["Bulk upload"])
logger = logging.getLogger("fareway")

SHEET_MAX_BYTES = 5_000_000


class DraftOut(BaseModel):
    id: int
    source: str
    original_name: str
    has_photo: bool
    file_type: str | None
    flags: list[str]
    flag_note: str
    merchant: str
    date: date_type | None
    amount_cents: int | None
    category: str
    city: str
    memo: str


class UploadResult(BaseModel):
    drafts: list[DraftOut]
    skipped: list[str]  # files or rows that couldn't be used, with the reason
    ai_reading: bool


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    merchant: str = Field(min_length=1, max_length=120)
    date: date_type
    amount_cents: int = Field(gt=0, lt=10_000_000)
    category: Literal["airfare", "lodging", "ground", "meals", "client_entertainment", "car_rental", "other"]
    city: str = Field(default="", max_length=60)
    memo: str = Field(default="", max_length=300)


def _ensure_table(db: Session) -> None:
    ExpenseDraft.__table__.create(bind=db.get_bind(), checkfirst=True)


def _out(d: ExpenseDraft) -> DraftOut:
    return DraftOut(
        id=d.id, source=d.source, original_name=d.original_name, has_photo=bool(d.file_name), file_type=d.content_type,
        flags=[f for f in d.flags.split(",") if f], flag_note=d.flag_note, merchant=d.merchant,
        date=d.date, amount_cents=d.amount_cents, category=d.category, city=d.city, memo=d.memo,
    )


def _flag(d: ExpenseDraft, flag: str, note: str = "") -> None:
    flags = [f for f in d.flags.split(",") if f]
    if flag not in flags:
        flags.append(flag)
    d.flags = ",".join(flags)
    if note:
        d.flag_note = (d.flag_note + " " + note).strip()[:300]


def _check_duplicate_expense(db: Session, d: ExpenseDraft) -> None:
    """Flag a draft that matches an expense already on file (same day, amount, and merchant)."""
    if d.date is None or d.amount_cents is None or not d.merchant:
        return
    match = db.scalar(
        select(Expense).where(
            Expense.employee_id == d.employee_id,
            Expense.date == d.date,
            Expense.amount_cents == d.amount_cents,
        )
    )
    if match and (match.merchant.casefold() in d.merchant.casefold() or d.merchant.casefold() in match.merchant.casefold()):
        _flag(d, "duplicate", f"Looks like expense #{match.id}, already on file.")


def _new_draft(traveler: Employee, source: str, name: str) -> ExpenseDraft:
    return ExpenseDraft(
        company_id=traveler.company_id, employee_id=traveler.id, source=source,
        original_name=name[:200], status="needs_review", flags="", flag_note="",
        merchant="", category="", city="", memo="", created_at=datetime.now(timezone.utc),
    )


@router.get("")
def list_drafts(db: Session = Depends(get_db)) -> list[DraftOut]:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    rows = db.scalars(
        select(ExpenseDraft)
        .where(ExpenseDraft.employee_id == traveler.id, ExpenseDraft.status == "needs_review")
        .order_by(ExpenseDraft.id)
    )
    return [_out(d) for d in rows]


@router.post("/photos")
async def upload_photos(
    photos: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    reader: ReceiptReader | None = Depends(get_receipt_reader),
) -> UploadResult:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    if len(photos) > MAX_UPLOAD_FILES:
        raise HTTPException(status_code=422, detail=f"Up to {MAX_UPLOAD_FILES} photos at a time, please.")

    drafts: list[ExpenseDraft] = []
    skipped: list[str] = []
    seen_hashes: set[str] = set()

    for photo in photos:
        name = (photo.filename or "photo")[:200]
        data = await photo.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            skipped.append(f"{name}: larger than 10 MB")
            continue
        kind = files.sniff_type(data)
        if kind is None:
            skipped.append(f"{name}: not a JPEG, PNG, WebP, HEIC, or PDF file")
            continue
        try:
            prepared = files.prepare(data, kind)
        except files.UnreadableFile:
            skipped.append(f"{name}: the file couldn't be opened")
            continue

        digest = files.sha256(data)
        draft = _new_draft(traveler, "photo", name)
        draft.content_type = kind
        draft.file_sha256 = digest

        earlier = db.scalar(select(ExpenseDraft).where(
            ExpenseDraft.employee_id == traveler.id, ExpenseDraft.file_sha256 == digest
        ))
        if digest in seen_hashes or earlier is not None:
            _flag(draft, "duplicate", "This exact file was already uploaded.")
        seen_hashes.add(digest)

        # Blur only matters for camera photos, not PDFs made on a computer.
        if kind != "application/pdf":
            score = files.blur_score(prepared.preview)
            if score is not None and score < files.BLUR_THRESHOLD:
                _flag(draft, "blurry", "The photo looks blurry. Check the details or retake it.")
        if prepared.pages > 1:
            _flag(draft, "multi_page", f"This PDF has {prepared.pages} pages. Check that it's one receipt.")

        draft.file_name = files.save(data, kind)
        if prepared.preview is not data:
            draft.preview_name = files.save(prepared.preview, prepared.preview_type)
        draft.preview_type = prepared.preview_type

        if reader is not None:
            try:
                # Claude reads PDFs directly; HEIC photos are sent as their JPEG preview.
                send, send_type = (data, kind) if kind != "image/heic" else (prepared.preview, prepared.preview_type)
                fields = parse_fields(reader.read(send, send_type))
            except Exception:
                logger.exception("receipt reading failed")
                fields = None
            if fields is None:
                _flag(draft, "unread", "Couldn't read this receipt automatically. Fill in the details.")
            elif not fields.readable:
                _flag(draft, "unreadable", "This doesn't look like a readable receipt.")
            else:
                draft.merchant, draft.date, draft.amount_cents = fields.merchant, fields.date, fields.amount_cents
                draft.city, draft.category = fields.city, fields.category
        else:
            _flag(draft, "manual", "Automatic reading is off. Fill in the details.")

        _check_duplicate_expense(db, draft)
        db.add(draft)
        drafts.append(draft)

    db.commit()
    return UploadResult(drafts=[_out(d) for d in drafts], skipped=skipped, ai_reading=reader is not None)


@router.post("/spreadsheet")
async def upload_spreadsheet(file: UploadFile = File(...), db: Session = Depends(get_db)) -> UploadResult:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    data = await file.read(SHEET_MAX_BYTES + 1)
    if len(data) > SHEET_MAX_BYTES:
        raise HTTPException(status_code=422, detail="Spreadsheets can be up to 5 MB.")
    try:
        rows = read_sheet(data, file.filename or "")
    except SheetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    drafts: list[ExpenseDraft] = []
    seen: set[tuple] = set()
    for row in rows:
        d = _new_draft(traveler, "spreadsheet", f"{file.filename or 'sheet'} · row {row.row_number}")
        d.merchant, d.date, d.amount_cents = row.merchant, row.date, row.amount_cents
        d.category, d.city, d.memo = row.category, row.city, row.memo
        if row.problems:
            _flag(d, "incomplete", "Row " + str(row.row_number) + ": " + ", ".join(row.problems) + ".")
        key = (d.date, d.amount_cents, d.merchant.casefold())
        if d.date and d.amount_cents and key in seen:
            _flag(d, "duplicate", "Same date, merchant, and amount as another row in this file.")
        seen.add(key)
        _check_duplicate_expense(db, d)
        db.add(d)
        drafts.append(d)
    db.commit()
    return UploadResult(drafts=[_out(d) for d in drafts], skipped=[], ai_reading=False)


def _get_draft(db: Session, draft_id: int) -> ExpenseDraft:
    _ensure_table(db)
    traveler = _demo_traveler(db)
    d = db.scalar(select(ExpenseDraft).where(
        ExpenseDraft.id == draft_id, ExpenseDraft.employee_id == traveler.id,
        ExpenseDraft.status == "needs_review",
    ))
    if d is None:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return d


@router.get("/{draft_id}/photo")
def draft_photo(draft_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)) -> FileResponse:
    d = _get_draft(db, draft_id)
    name = d.preview_name or d.file_name
    media = d.preview_type or d.content_type
    if not name or not media:
        raise HTTPException(status_code=404, detail="No photo for this draft.")
    return FileResponse(files.path_for(name), media_type=media, headers={"Content-Disposition": "inline"})


@router.get("/{draft_id}/original")
def draft_original(draft_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)) -> FileResponse:
    """Download the file exactly as it was uploaded (the receipt of record)."""
    d = _get_draft(db, draft_id)
    if not d.file_name or not d.content_type:
        raise HTTPException(status_code=404, detail="No file for this draft.")
    ext = files.EXTENSIONS.get(d.content_type, "")
    return FileResponse(
        files.path_for(d.file_name), media_type=d.content_type,
        filename=f"receipt-{d.id}{ext}",  # a safe name, not the uploaded one
    )


@router.post("/{draft_id}/confirm")
def confirm_draft(
    body: ConfirmIn, draft_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)
) -> dict:
    d = _get_draft(db, draft_id)
    trip = db.scalar(select(Trip).where(
        Trip.employee_id == d.employee_id, Trip.start_date <= body.date, Trip.end_date >= body.date
    ))
    expense = Expense(
        company_id=d.company_id, employee_id=d.employee_id, trip_id=trip.id if trip else None,
        date=body.date, merchant=" ".join(body.merchant.split()), category=body.category,
        amount_cents=body.amount_cents, city=" ".join(body.city.split()),
        has_receipt=d.source == "photo", memo=" ".join(body.memo.split()), payment_method="personal_card",
    )
    db.add(expense)
    db.flush()
    d.status, d.expense_id = "confirmed", expense.id
    d.merchant, d.date, d.amount_cents = expense.merchant, expense.date, expense.amount_cents
    d.category, d.city, d.memo = expense.category, expense.city, expense.memo
    db.commit()
    return {"expense_id": expense.id, "trip_id": expense.trip_id}


@router.delete("/{draft_id}")
def discard_draft(draft_id: int = Path(ge=1, le=2_147_483_647), db: Session = Depends(get_db)) -> dict:
    d = _get_draft(db, draft_id)
    for name in (d.file_name, d.preview_name):
        if name:
            try:
                files.path_for(name).unlink(missing_ok=True)
            except ValueError:
                pass
    db.delete(d)
    db.commit()
    return {"discarded": draft_id}


CATEGORY_CHOICES = CATEGORIES
