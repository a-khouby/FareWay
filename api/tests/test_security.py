"""Checks that the security protections stay in place as the code changes."""

from fastapi.testclient import TestClient

from app.main import app


@app.get("/api/_test_crash")
def _crash():
    raise RuntimeError("secret internal detail")


client = TestClient(app, raise_server_exceptions=False)


def test_security_headers_present():
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["Cache-Control"] == "no-store"
    assert "X-Request-ID" in r.headers


def test_unknown_origin_not_allowed_by_cors():
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_own_origin_allowed_by_cors():
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_untrusted_host_rejected():
    r = client.get("/api/health", headers={"Host": "evil.example"})
    assert r.status_code == 400


def test_oversized_request_rejected():
    r = client.post("/api/health", content=b"x" * 1_000_001)
    assert r.status_code == 413


def test_errors_do_not_leak_details():
    r = client.get("/api/_test_crash")
    assert r.status_code == 500
    assert "secret internal detail" not in r.text
    assert r.json()["detail"] == "Something went wrong."
