"""Load the fake company into the database.

Usage (from the api folder):
    python -m app.seed            # default seed 42
    python -m app.seed --seed 7   # a different company

This wipes and recreates the tables, so only use it on a development database.
"""

import argparse
from collections import Counter

from app.config import IS_PRODUCTION
from app.db import engine
from app.models import Base
from app.seed.generator import generate_company
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session


def main() -> None:
    if IS_PRODUCTION:
        raise SystemExit("Refusing to load fake data into a production database.")

    parser = argparse.ArgumentParser(description="Load a fake company into the database.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--year", type=int, default=2026)
    args = parser.parse_args()

    data = generate_company(seed=args.seed, year=args.year)

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add(data.company)
        session.flush()
        # Managers first, so everyone's manager exists before they do
        for emp in sorted(data.employees, key=lambda e: e.id):
            session.add(emp)
            session.flush()
        session.add_all(data.trips)
        session.flush()
        session.add_all(data.expenses)
        session.flush()
        session.add_all(data.issues)
        session.commit()

        # The demo rows were inserted with fixed IDs, so tell Postgres where to continue
        # numbering. Without this, the next new expense would reuse an ID and fail.
        if engine.dialect.name == "postgresql":
            for table in Base.metadata.sorted_tables:
                if "id" in table.c:
                    top = session.scalar(select(func.max(table.c.id))) or 0
                    session.execute(
                        text("SELECT setval(pg_get_serial_sequence(:t, 'id'), :v, false)"),
                        {"t": table.name, "v": top + 1},
                    )
            session.commit()

    total = sum(e.amount_cents for e in data.expenses) / 100
    print(f"Loaded {data.company.name}:")
    print(f"  {len(data.employees)} employees, {len(data.trips)} trips, {len(data.expenses)} expenses")
    print(f"  ${total:,.2f} total spend")
    print(f"  {len(data.issues)} planted problems: {dict(Counter(i.issue_type for i in data.issues))}")


if __name__ == "__main__":
    main()
