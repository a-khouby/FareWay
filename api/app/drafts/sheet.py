"""Reading expenses from a spreadsheet (CSV or Excel).

Column names are matched loosely ("Amount", "Total", "Cost" all work). Each row becomes a
draft. Rows with problems still come in, flagged, so nothing silently disappears.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from app.config import MAX_SHEET_ROWS
from app.drafts.reading import CATEGORIES

COLUMN_NAMES = {
    "date": {"date", "transaction date", "expense date", "day"},
    "merchant": {"merchant", "vendor", "payee", "description", "store", "name"},
    "amount": {"amount", "total", "cost", "price", "amount usd", "amount ($)", "total ($)"},
    "category": {"category", "type", "expense type"},
    "city": {"city", "location"},
    "memo": {"memo", "notes", "note", "purpose", "business purpose"},
}

# Friendly category names people type, mapped to FareWay's categories.
CATEGORY_WORDS = {
    "air": "airfare", "airfare": "airfare", "flight": "airfare", "flights": "airfare",
    "hotel": "lodging", "hotels": "lodging", "lodging": "lodging",
    "uber": "ground", "lyft": "ground", "taxi": "ground", "ride": "ground", "rides": "ground",
    "ground": "ground", "parking": "ground", "transport": "ground",
    "meal": "meals", "meals": "meals", "food": "meals", "dinner": "meals", "lunch": "meals",
    "breakfast": "meals", "client dinner": "client_entertainment", "entertainment": "client_entertainment",
    "client entertainment": "client_entertainment", "car": "car_rental", "car rental": "car_rental",
    "rental car": "car_rental", "other": "other",
}


class SheetError(ValueError):
    pass


@dataclass
class SheetRow:
    row_number: int
    merchant: str = ""
    date: date | None = None
    amount_cents: int | None = None
    category: str = ""
    city: str = ""
    memo: str = ""
    problems: list[str] = field(default_factory=list)


def _norm(header: object) -> str:
    return re.sub(r"\s+", " ", str(header or "")).strip().casefold()


def _match_columns(headers: list[object]) -> dict[str, int]:
    found: dict[str, int] = {}
    for i, h in enumerate(headers):
        name = _norm(h)
        for key, options in COLUMN_NAMES.items():
            if key not in found and name in options:
                found[key] = i
    missing = [k for k in ("date", "merchant", "amount") if k not in found]
    if missing:
        raise SheetError(
            "Couldn't find these columns: " + ", ".join(missing)
            + ". Name them Date, Merchant, and Amount (Category, City, and Memo are optional)."
        )
    return found


def _parse_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = re.sub(r"[,$\s]", "", str(value or ""))
        if not re.fullmatch(r"-?\d+(\.\d{1,2})?", text):
            return None
        number = float(text)
    if not 0 < number < 100_000:
        return None
    return round(number * 100)


def _parse_category(value: object) -> str:
    text = _norm(value)
    if text in CATEGORIES:
        return text
    return CATEGORY_WORDS.get(text, "")


def _clean_text(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def _rows_from_csv(data: bytes) -> list[list[object]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return [row for row in csv.reader(io.StringIO(text))]


def _rows_from_xlsx(data: bytes) -> list[list[object]]:
    import defusedxml  # noqa: F401  (protects openpyxl's XML parsing from malicious files)
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise SheetError("That Excel file couldn't be opened.") from exc
    ws = wb.worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True, max_row=MAX_SHEET_ROWS + 2)]
    wb.close()
    return rows


def read_sheet(data: bytes, filename: str) -> list[SheetRow]:
    name = filename.casefold()
    if name.endswith(".xlsx") or data.startswith(b"PK\x03\x04"):
        rows = _rows_from_xlsx(data)
    elif name.endswith(".csv") or name.endswith(".txt"):
        rows = _rows_from_csv(data)
    else:
        raise SheetError("Upload a .csv or .xlsx file.")

    rows = [r for r in rows if any(str(c or "").strip() for c in r)]
    if not rows:
        raise SheetError("The spreadsheet is empty.")
    cols = _match_columns(rows[0])
    body = rows[1:]
    if len(body) > MAX_SHEET_ROWS:
        raise SheetError(f"Up to {MAX_SHEET_ROWS} rows per upload, please.")

    out = []
    for n, r in enumerate(body, start=2):
        get = lambda key: r[cols[key]] if key in cols and cols[key] < len(r) else None  # noqa: E731
        row = SheetRow(
            row_number=n,
            merchant=_clean_text(get("merchant"), 120),
            date=_parse_date(get("date")),
            amount_cents=_parse_amount(get("amount")),
            category=_parse_category(get("category")),
            city=_clean_text(get("city"), 60),
            memo=_clean_text(get("memo"), 300),
        )
        if not row.merchant:
            row.problems.append("missing merchant")
        if row.date is None:
            row.problems.append("date not recognized")
        if row.amount_cents is None:
            row.problems.append("amount not recognized")
        out.append(row)
    return out
