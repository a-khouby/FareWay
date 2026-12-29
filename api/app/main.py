"""FareWay API.

Run it with:  uvicorn app.main:app --reload
Then open http://localhost:8000/docs to see and try every endpoint.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import database_is_up

app = FastAPI(title="FareWay API")

# Lets the React dev server (port 5173) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    """Quick check that the API is running and can reach the database."""
    return {"api": "ok", "database": "ok" if database_is_up() else "down"}
