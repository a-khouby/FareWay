"""Attack-style probes: send the kinds of requests an attacker would, and check the API holds up.

None of these should ever cause a 500 error or leak internal details.
"""

import os
import subprocess
import sys
import textwrap

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)
API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_unsupported_methods_rejected():
    for method in ("TRACE", "PUT", "DELETE", "PATCH"):
        r = client.request(method, "/api/health")
        assert r.status_code == 405, method


def test_cors_preflight_from_unknown_origin_denied():
    r = client.options(
        "/api/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers.get("access-control-allow-origin") != "https://evil.example"
    assert r.headers.get("access-control-allow-origin") != "*"


def test_invalid_content_length_rejected():
    r = client.get("/api/health", headers={"Content-Length": "abc"})
    assert r.status_code == 400


@pytest.mark.parametrize(
    "path",
    [
        "/api/../../etc/passwd",
        "/api/%2e%2e/%2e%2e/etc/passwd",
        "/api/health/../../../.env",
        "/.env",
        "/.git/config",
    ],
)
def test_path_traversal_and_hidden_files_not_served(path):
    r = client.get(path)
    assert r.status_code == 404
    assert "root:" not in r.text
    assert "DATABASE_URL" not in r.text


@pytest.mark.parametrize(
    "query",
    [
        "?id=1' OR '1'='1",
        "?q=<script>alert(1)</script>",
        "?x=" + "A" * 8000,
        "?a=%00%ff%fe",
    ],
)
def test_hostile_query_strings_do_not_crash(query):
    r = client.get("/api/health" + query)
    assert r.status_code == 200
    assert "<script>" not in r.text


def test_responses_are_json_not_html():
    r = client.get("/api/health")
    assert r.headers["content-type"].startswith("application/json")


def test_not_found_does_not_leak_framework_details():
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert "Traceback" not in r.text


def _run_in_production(code: str) -> str:
    env = {**os.environ, "ENVIRONMENT": "production", "DATABASE_URL": "postgresql+psycopg://u:p@localhost:1/x"}
    result = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=API_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_production_hides_docs_and_sets_hsts():
    out = _run_in_production(
        """
        from fastapi.testclient import TestClient
        from app.main import app
        c = TestClient(app)
        print(c.get('/docs').status_code, c.get('/openapi.json').status_code)
        print(c.get('/api/health').headers.get('strict-transport-security'))
        """
    )
    lines = out.strip().splitlines()
    assert lines[0] == "404 404"
    assert "max-age=" in lines[1]


def test_production_refuses_to_start_without_database_url():
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    env["ENVIRONMENT"] = "production"
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=API_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    assert "DATABASE_URL must be set in production" in result.stderr
