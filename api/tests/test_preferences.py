"""Tests for the traveler's seat preferences."""


def test_defaults_before_anything_is_saved(seeded_client):
    client, _ = seeded_client
    body = client.get("/api/preferences").json()
    assert body["seat"] == "aisle"
    assert body["avoid_middle"] is True
    assert body["traveler"]


def test_saved_preferences_come_back(seeded_client):
    client, _ = seeded_client
    new = {"seat": "window", "exit_row": True, "avoid_middle": True, "cabin_position": "front"}
    assert client.put("/api/preferences", json=new).status_code == 200
    body = client.get("/api/preferences").json()
    assert {k: body[k] for k in new} == new
    # Put the defaults back so other tests see a clean state.
    client.put("/api/preferences", json={"seat": "aisle", "exit_row": False, "avoid_middle": True, "cabin_position": "any"})


def test_bad_values_are_rejected(seeded_client):
    client, _ = seeded_client
    assert client.put("/api/preferences", json={"seat": "middle"}).status_code == 422
    assert client.put("/api/preferences", json={"cabin_position": "cockpit"}).status_code == 422
    assert client.put("/api/preferences", json={"seat": "aisle", "is_admin": True}).status_code == 422
    assert client.put("/api/preferences", json={"exit_row": "yes please"}).status_code == 422
