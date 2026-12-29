"""Shared test setup: a throwaway in-memory database filled with the fake company.

Tests never touch your real database.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base
from app.seed.generator import generate_company


@pytest.fixture(scope="session")
def seeded_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    data = generate_company(seed=42)
    with Session(engine) as s:
        s.add(data.company)
        s.add_all(sorted(data.employees, key=lambda e: e.id))
        s.flush()
        s.add_all(data.trips)
        s.add_all(data.expenses)
        s.flush()
        s.add_all(data.issues)
        s.commit()

    TestSession = sessionmaker(bind=engine)

    def override():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    yield TestClient(app), generate_company(seed=42)
    app.dependency_overrides.clear()
