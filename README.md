# FareWay

Travel planning and expense reporting for people who travel for work.

**Status:** in development (Phase 1: expense core)

## What it does

- Plans business trips: flights, hotels, rental cars, and rides to and from the airport
- Compares the full cost of each trip option, not just the ticket price
- Follows company travel policy and each traveler's preferences
- Books only after the traveler confirms
- Collects expenses from bookings, linked cards, receipt photos, rideshare receipts, and mileage
- Builds expense reports with a receipt attached to every line
- Routes reports to a manager and finance for approval
- Shows monthly, quarterly, and yearly spending reports
- Forecasts travel costs for upcoming quarters

## User roles

- Traveler
- Travel booker
- Manager
- Finance admin
- Owner

## Design approach

- Core logic (search, cost comparison, policy checks, approvals, reports) is regular code
- AI is used only for reading trip requests and receipts and explaining recommendations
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
| Travel booking | Duffel (test mode) |
| Card transactions | Plaid (sandbox) |
| Testing and CI | pytest, Vitest, GitHub Actions |

## Roadmap

- [ ] Expense core: test company, expense checks, dashboard, scorecard
- [ ] Roles, approvals, and email notifications
- [ ] Trip planning: flights, hotels, cars
- [ ] Spending capture: cards, receipts, rides, mileage
- [ ] Expense report submission and review
- [ ] Spending reports
- [ ] Forecasting
- [ ] Mobile app
- [ ] Disruption handling and meal allowances
- [ ] Group travel and per diems

## Author

[Ashcon](https://github.com/a-khouby)
