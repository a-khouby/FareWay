# FareWay

Travel planning and expense reporting for people who travel for work.

**Status:** in development (Phase 1: expense core)

## Trip planning

- Plans a full trip from one request: flights, hotel, rental car or rides, and travel between home and the airport
- Compares the total cost of each trip option, not just the ticket price
- Weighs hotel location against meeting and venue locations (for example, a hotel near the venue vs. a cheaper one plus a car and parking)
- Prefers nonstop flights
- Books reasonable departure times and avoids early-morning flights
- Does not default to budget airlines just because they are cheaper
- Lets travelers choose between cheapest, refundable, or same-day-change fares
- Follows company travel policy and each traveler's preferences
- Books only after the traveler confirms

## Expense capture

- Bookings are added to expenses automatically
- Travelers can link their own cards or use the company card
- Receipt photos taken on a phone are read and added to the expense report
- Bulk upload: drag and drop many receipt photos at once, and each becomes a draft expense to confirm
- Flags duplicate or unreadable receipts
- Reads Uber and Lyft receipt emails to fill in ride costs and travel dates
- Tracks mileage
- Meal delivery (DoorDash, Uber Eats) is simulated for now

## Expense reports and approvals

- Built-in expense reports, with no outside spreadsheet needed
- Every line item links to its receipt
- Rule-based checks run before a report is submitted
- Reports go to a manager and finance, who approve them or send them back for changes

## Roles and notifications

- Roles: traveler, travel booker, manager, finance admin, owner
- Managers and admins get email notifications about bookings and reports

## Reports and forecasting

- Monthly, quarterly, and yearly spending for each person, with charts
- Year-end "Wrapped" spending summaries
- Forecasts of travel costs for upcoming quarters, used to plan bookings ahead

## Design approach

- Core logic (search, cost comparison, ranking, policy checks, approvals, reports) is regular code
- AI is used only for messy input: reading trip requests and receipts, and explaining recommendations
- A small, low-cost model handles most AI tasks, and a larger model is used only for complex multi-city trips
- A generated test company with known answers is used to measure accuracy
- Automated checks block changes that lower accuracy

## Tech stack

| Layer | Choice |
| --- | --- |
| Web app | React, TypeScript |
| Mobile app (planned) | React Native (Expo) |
| Backend | Python, FastAPI |
| Database | Postgres |
| AI | Claude (Anthropic API) |
| Travel booking | Duffel (test mode): flights, hotels, cars |
| Card transactions | Plaid (sandbox) |
| Testing and CI | pytest, Vitest, GitHub Actions |

## Running locally

Requires Node.js, Python 3.12+, and Docker.

```bash
# 1. Start the database
docker compose up -d

# 2. Start the API (in one terminal)
cd api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed          # load the demo company (Northwind Medical Supply)
uvicorn app.main:app --reload --no-server-header

# 3. Start the web app (in another terminal)
cd web
npm install
npm run dev
```

Open http://localhost:5173 for the landing page, or http://localhost:5173/app for the app. The sidebar shows whether the API and database are connected. API docs are at http://localhost:8000/docs.

Run the API tests with `cd api && pytest`.

## Demo data

`python -m app.seed` creates a fake company, Northwind Medical Supply: 21 employees across every role and a full year of travel (about 140 trips and 2,000 expenses). About 6% of expenses have a problem planted on purpose, such as duplicates, hotels over the nightly limit, missing receipts, expenses outside the trip, and personal purchases. The planted problems are saved as an answer key, which is used to score how well FareWay's expense checks catch them. The same seed always produces the same company, so scores are repeatable.

## Security

- Built against the OWASP Top 10:2025, with automated security tests
- Follows SOC 2 practices (see the [control checklist](docs/soc2-controls.md))
- See [SECURITY.md](SECURITY.md) for details and how to report a vulnerability

## Roadmap

- [ ] Expense core: test company, expense checks, dashboard, scorecard
- [ ] Roles, approvals, and email notifications
- [ ] Trip planning: flights, hotels, cars
- [ ] Expense capture: cards, receipt photos, bulk upload, rides, mileage
- [ ] Expense report submission and review
- [ ] Spending reports and Wrapped summaries
- [ ] Forecasting
- [ ] Mobile app
- [ ] Disruption handling and meals
- [ ] Group travel and per diems

## Author

[Ashcon](https://github.com/a-khouby)
