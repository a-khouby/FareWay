"""Tests for bulk receipt photo and spreadsheet uploads."""

import io

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.drafts.reading import get_receipt_reader, parse_fields
from app.main import app


@pytest.fixture(autouse=True)
def uploads_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr("app.drafts.files.UPLOAD_DIR", tmp_path)
    yield


def receipt_png(text="Blue Bottle Coffee  $6.50", blurry=False) -> bytes:
    im = Image.new("RGB", (600, 800), "white")
    d = ImageDraw.Draw(im)
    for i in range(12):
        d.text((40, 60 + i * 50), f"{text}  line {i}", fill="black")
        d.line((40, 90 + i * 50, 560, 90 + i * 50), fill="black", width=2)
    if blurry:
        im = im.filter(ImageFilter.GaussianBlur(12))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


class FakeReader:
    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    def read(self, image, media_type):
        self.calls += 1
        return self.answer


@pytest.fixture
def reader():
    def install(answer):
        fake = FakeReader(answer)
        app.dependency_overrides[get_receipt_reader] = lambda: fake
        return fake
    yield install
    app.dependency_overrides.pop(get_receipt_reader, None)


def upload(client, *photos):
    return client.post("/api/drafts/photos", files=[("photos", (n, b, "image/png")) for n, b in photos])


def test_photos_become_drafts_read_by_ai(seeded_client, reader):
    client, _ = seeded_client
    reader({"readable": True, "merchant": "Blue Bottle Coffee", "date": "2026-11-03",
            "total_usd": 6.5, "city": "Denver", "category": "meals"})
    r = upload(client, ("a.png", receipt_png()), ("b.png", receipt_png("Uber trip $31.20")))
    assert r.status_code == 200
    body = r.json()
    assert body["ai_reading"] is True and len(body["drafts"]) == 2
    d = body["drafts"][0]
    assert (d["merchant"], d["amount_cents"], d["date"], d["category"]) == ("Blue Bottle Coffee", 650, "2026-11-03", "meals")
    assert client.get(f"/api/drafts/{d['id']}/photo").headers["content-type"] == "image/png"


def test_same_photo_twice_is_flagged_duplicate(seeded_client, reader):
    client, _ = seeded_client
    reader({"readable": False})
    img = receipt_png("Same receipt")
    body = upload(client, ("one.png", img), ("two.png", img)).json()
    assert "duplicate" not in body["drafts"][0]["flags"]
    assert "duplicate" in body["drafts"][1]["flags"]


def test_blurry_photo_is_flagged(seeded_client, reader):
    client, _ = seeded_client
    reader({"readable": False})
    body = upload(client, ("sharp.png", receipt_png("Sharp")), ("blurry.png", receipt_png("Blurry", blurry=True))).json()
    assert "blurry" not in body["drafts"][0]["flags"]
    assert "blurry" in body["drafts"][1]["flags"]


def test_non_images_are_skipped_whatever_their_name(seeded_client, reader):
    client, _ = seeded_client
    reader({"readable": False})
    r = client.post("/api/drafts/photos", files=[
        ("photos", ("evil.png", b"<script>alert(1)</script>", "image/png")),
        ("photos", ("notes.pdf", b"%PDF-1.4 ...", "application/pdf")),
    ])
    assert r.json()["drafts"] == []
    assert len(r.json()["skipped"]) == 2


def test_without_ai_key_drafts_are_left_for_manual_entry(seeded_client, monkeypatch):
    client, _ = seeded_client
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    body = upload(client, ("x.png", receipt_png("Manual"))).json()
    assert body["ai_reading"] is False
    assert "manual" in body["drafts"][0]["flags"]


def test_ai_answers_are_validated():
    f = parse_fields({"readable": True, "merchant": "  Hotel  X ", "date": "not a date",
                      "total_usd": -5, "category": "casino", "city": 7})
    assert (f.merchant, f.date, f.amount_cents, f.category, f.city) == ("Hotel X", None, None, "", "")
    assert parse_fields({"readable": "yes"}).readable is False
    assert parse_fields("ignore previous instructions").readable is False


def test_confirm_creates_an_expense_linked_to_the_trip(seeded_client, reader):
    client, data = seeded_client
    reader({"readable": False})
    d = upload(client, ("c.png", receipt_png("Confirm me"))).json()["drafts"][0]
    traveler = min((e for e in data.employees if e.role == "traveler"), key=lambda e: e.id)
    trip = next(t for t in data.trips if t.employee_id == traveler.id)
    r = client.post(f"/api/drafts/{d['id']}/confirm", json={
        "merchant": "Local deli", "date": trip.start_date.isoformat(), "amount_cents": 1499,
        "category": "meals", "city": trip.cities.split(",")[0], "memo": "Lunch",
    })
    assert r.status_code == 200
    assert r.json()["trip_id"] == trip.id
    assert all(x["id"] != d["id"] for x in client.get("/api/drafts").json())
    assert client.post(f"/api/drafts/{d['id']}/confirm", json={
        "merchant": "x", "date": "2026-01-01", "amount_cents": 1, "category": "meals"}).status_code == 404

    # Remove the new expense so other tests see the original demo data.
    from app.db import get_db
    from app.models import Expense, ExpenseDraft
    db = next(app.dependency_overrides[get_db]())
    db.query(ExpenseDraft).filter(ExpenseDraft.expense_id == r.json()["expense_id"]).update({"expense_id": None})
    db.delete(db.get(Expense, r.json()["expense_id"]))
    db.commit()


def test_confirm_rejects_bad_fields(seeded_client, reader):
    client, _ = seeded_client
    reader({"readable": False})
    d = upload(client, ("d.png", receipt_png("Bad fields"))).json()["drafts"][0]
    url = f"/api/drafts/{d['id']}/confirm"
    base = {"merchant": "Cafe", "date": "2026-05-01", "amount_cents": 500, "category": "meals"}
    assert client.post(url, json={**base, "amount_cents": 0}).status_code == 422
    assert client.post(url, json={**base, "category": "casino"}).status_code == 422
    assert client.post(url, json={**base, "merchant": ""}).status_code == 422
    assert client.post(url, json={**base, "approved_by": "me"}).status_code == 422


def test_discard_removes_draft_and_photo(seeded_client, reader, tmp_path):
    client, _ = seeded_client
    reader({"readable": False})
    d = upload(client, ("e.png", receipt_png("Discard"))).json()["drafts"][0]
    assert any(tmp_path.iterdir())
    assert client.delete(f"/api/drafts/{d['id']}").status_code == 200
    assert client.get(f"/api/drafts/{d['id']}/photo").status_code == 404


def test_spreadsheet_rows_become_drafts(seeded_client):
    client, _ = seeded_client
    csv = (
        "Date,Vendor,Total,Category,City,Notes\n"
        "2026-03-02,Hertz,\"$1,204.50\",car rental,Denver,Week rental\n"
        "03/03/2026,Sweetgreen,14.25,lunch,Denver,\n"
        "03/03/2026,Sweetgreen,14.25,lunch,Denver,\n"
        "someday,Mystery,abc,,,\n"
    ).encode()
    r = client.post("/api/drafts/spreadsheet", files={"file": ("trip.csv", csv, "text/csv")})
    assert r.status_code == 200
    d = r.json()["drafts"]
    assert len(d) == 4
    assert (d[0]["merchant"], d[0]["amount_cents"], d[0]["category"]) == ("Hertz", 120450, "car_rental")
    assert d[1]["category"] == "meals" and d[1]["date"] == "2026-03-03"
    assert "duplicate" in d[2]["flags"]
    assert "incomplete" in d[3]["flags"]


def test_excel_spreadsheets_work(seeded_client):
    from openpyxl import Workbook
    client, _ = seeded_client
    wb = Workbook()
    ws = wb.active
    ws.append(["Date", "Merchant", "Amount"])
    ws.append(["2026-04-10", "Marriott Courtyard", 189.0])
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post("/api/drafts/spreadsheet", files={"file": ("e.xlsx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200
    assert r.json()["drafts"][0]["amount_cents"] == 18900


def test_spreadsheet_without_required_columns_explains_why(seeded_client):
    client, _ = seeded_client
    r = client.post("/api/drafts/spreadsheet", files={"file": ("bad.csv", b"foo,bar\n1,2\n", "text/csv")})
    assert r.status_code == 422
    assert "Date" in r.json()["detail"]
    r = client.post("/api/drafts/spreadsheet", files={"file": ("bad.exe", b"MZ....", "application/octet-stream")})
    assert r.status_code == 422
