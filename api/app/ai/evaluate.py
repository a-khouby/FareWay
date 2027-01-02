"""Measure how good the AI second opinion is, using the demo company.

Usage (from the api folder, with ANTHROPIC_API_KEY set):
    python -m app.ai.evaluate             # 20 personal + 20 business expenses
    python -m app.ai.evaluate --each 10   # smaller, cheaper run

Two groups are reviewed:
- Personal: purchases the generator planted on purpose (Sephora, Apple Store, ...). The AI
  should say "likely_personal".
- Business: real trip expenses (rides, client dinners, rental cars) whose memo has been
  blanked out to something vague like "misc". The AI should NOT call these personal,
  because a vague memo alone isn't proof of anything.

The number to watch most is false accusations: business expenses the AI called personal.
"""

import argparse
import copy
import random
import sys
from collections import Counter

from app.ai.review import get_ai_client, review_expense
from app.seed.generator import generate_company

VAGUE_MEMOS = ["misc", "", "work stuff", "expense"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the AI expense review on demo data.")
    parser.add_argument("--each", type=int, default=20, help="expenses per group")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    ai = get_ai_client()
    if ai is None:
        sys.exit("Set ANTHROPIC_API_KEY first.")

    data = generate_company(seed=args.seed)
    # Picking samples, not security.
    rng = random.Random(args.seed)  # nosec B311
    trips = {t.id: t for t in data.trips}
    flagged = {i.expense_id for i in data.issues}
    personal_ids = {i.expense_id for i in data.issues if i.issue_type == "personal"}

    personal = [e for e in data.expenses if e.id in personal_ids]
    business_pool = [
        e for e in data.expenses
        if e.id not in flagged and e.category in ("ground", "client_entertainment", "car_rental")
    ]
    personal = rng.sample(personal, min(args.each, len(personal)))
    business = []
    for e in rng.sample(business_pool, min(args.each, len(business_pool))):
        vague = copy.copy(e)
        vague.memo = rng.choice(VAGUE_MEMOS)
        business.append(vague)

    results = {"personal": Counter(), "business": Counter()}
    for group, items in (("personal", personal), ("business", business)):
        for e in items:
            verdict = review_expense(ai, e, trips.get(e.trip_id))
            results[group][verdict.verdict] += 1
            print(f"[{group:8}] {e.merchant[:28]:28} ${e.amount_cents / 100:>8.2f}  memo={e.memo!r:14} "
                  f"-> {verdict.verdict} ({verdict.confidence})")

    caught = results["personal"]["likely_personal"]
    accused = results["business"]["likely_personal"]
    print()
    print(f"Model: {ai.model}")
    print(f"Personal purchases caught:        {caught}/{len(personal)} ({caught / len(personal):.0%})")
    print(f"Business expenses wrongly accused: {accused}/{len(business)} ({accused / len(business):.0%})")
    print(f"Personal verdicts: {dict(results['personal'])}")
    print(f"Business verdicts: {dict(results['business'])}")


if __name__ == "__main__":
    main()
