"""Tests for TSA PreCheck, CLEAR, and frequent flyer numbers."""

import os
import subprocess
import sys

from sqlalchemy import select

from app.crypto import decrypt
from app.models import TravelerProgram

KTN = "TT1234567"


def test_known_traveler_number_is_masked_and_encrypted(seeded_client):
    client, _ = seeded_client
    r = client.put("/api/travel-programs/known-traveler", json={"number": "tt12-34 567"})
    assert r.status_code == 200
    assert r.json()["known_traveler"] == {"last4": "4567"}
    assert KTN not in r.text

    # What's in the database is encrypted, not the number itself.
    from app.db import get_db
    from app.main import app
    db = next(app.dependency_overrides[get_db]())
    row = db.scalar(select(TravelerProgram).where(TravelerProgram.kind == "known_traveler"))
    assert KTN not in row.number_encrypted
    assert decrypt(row.number_encrypted) == KTN

    assert KTN not in client.get("/api/travel-programs").text
    assert client.delete("/api/travel-programs/known-traveler").json()["known_traveler"] is None


def test_bad_known_traveler_numbers_are_rejected(seeded_client):
    client, _ = seeded_client
    for bad in ["123", "ABCDEFGHIJKLMN", "12345678!", "<script>"]:
        assert client.put("/api/travel-programs/known-traveler", json={"number": bad}).status_code == 422


def test_clear_can_be_turned_on_and_off(seeded_client):
    client, _ = seeded_client
    assert client.put("/api/travel-programs/clear", json={"enabled": True}).json()["has_clear"] is True
    assert client.put("/api/travel-programs/clear", json={"enabled": True}).json()["has_clear"] is True
    assert client.put("/api/travel-programs/clear", json={"enabled": False}).json()["has_clear"] is False


def test_frequent_flyer_numbers(seeded_client):
    client, _ = seeded_client
    body = client.post("/api/travel-programs/frequent-flyer", json={"program": "united", "number": "ab 123456"}).json()
    assert body["frequent_flyer"] == [
        {"id": body["frequent_flyer"][0]["id"], "program": "united", "program_name": "United MileagePlus", "last4": "3456"}
    ]
    # Saving the same airline again replaces the number instead of adding a second one.
    body = client.post("/api/travel-programs/frequent-flyer", json={"program": "united", "number": "ZZ999999"}).json()
    assert len(body["frequent_flyer"]) == 1 and body["frequent_flyer"][0]["last4"] == "9999"
    assert "ZZ999999" not in client.get("/api/travel-programs").text

    ff_id = body["frequent_flyer"][0]["id"]
    assert client.delete(f"/api/travel-programs/frequent-flyer/{ff_id}").json()["frequent_flyer"] == []
    assert client.delete(f"/api/travel-programs/frequent-flyer/{ff_id}").status_code == 404


def test_bad_frequent_flyer_input_is_rejected(seeded_client):
    client, _ = seeded_client
    url = "/api/travel-programs/frequent-flyer"
    assert client.post(url, json={"program": "spirit-of-evil", "number": "12345678"}).status_code == 422
    assert client.post(url, json={"program": "delta", "number": "12"}).status_code == 422
    assert client.post(url, json={"program": "delta", "number": "12345678", "owner": "someone"}).status_code == 422


def test_production_refuses_to_use_the_development_key():
    api_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = {k: v for k, v in os.environ.items() if k != "FIELD_ENCRYPTION_KEY"}
    env.update(ENVIRONMENT="production", DATABASE_URL="postgresql+psycopg://u:p@localhost:1/x")
    result = subprocess.run(
        [sys.executable, "-c", "from app.crypto import encrypt; encrypt('x')"],
        cwd=api_dir, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode != 0
    assert "FIELD_ENCRYPTION_KEY must be set in production" in result.stderr
