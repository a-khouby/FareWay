# Expense checks

These read-only endpoints use the demo company. No migration or extra packages are needed.
Run `python -m pytest tests/test_checks.py` from api with the project environment active.

- GET /api/expenses/flagged?limit=20&offset=0 returns flagged expenses, newest first. The limit is 1–100. Checks run before pagination.
- GET /api/expenses/{expense_id}/checks returns one expense with its findings. An empty list means no rule matched. A missing or out-of-company ID returns 404.
- GET /api/scorecard compares the demo data against planted issues. Only this endpoint reads the answer key.

## Review assumptions

- A possible duplicate matches the same company, traveler, date, amount, category, city and merchant. Case and surrounding whitespace are ignored for city and merchant. The lowest ID is treated as the original. Meals also need matching trip, payment method and trimmed, case-insensitive memo. Without a transaction ID the match is provisional.
- Meal totals use expense ID order within each traveler and date. Each nonduplicate meal that takes or keeps the running total over the cap is flagged. A possible duplicate carries possible_meal_total_cents and limit_cents when counting all submitted meals could exceed the cap. This review amount does not create an extra confirmed violation. Client entertainment is separate.
- One lodging row represents one night. City names ignore case and surrounding spaces. Cities with no configured cap are skipped.
- The receipt threshold includes the exact limit. Trip dates include both endpoints. Unlinked expenses have no date check.
- Categories outside the allowlist trigger review for possible personal use. Payment method alone never triggers a finding.

Precision is the share of reported issues that match a label. Recall is the share of labels found. F1 combines both. Each match requires the same expense ID and rule. Undefined ratios are null. Scores are meaningful only for fully labeled demo data.
The flagged list streams newest days first, evaluating complete days and stopping when the page fills. Deep offsets still read preceding rows. The scorecard scans the company and retains findings and labels. For larger deployments, profile the date sort and consider a company/date/id index and cursor pagination.

## Dashboard

Open /app and expand a flagged expense for its reasons. The demo scorecard loads on demand. The Vite proxy defaults to port 8000. With the API on port 8001, start Vite from web with `FAREWAY_API_PORT=8001 npm run dev`. Existing seeded data is sufficient.
