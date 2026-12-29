# FareWay

**An AI-assisted travel and expense app for people who travel for work.**

Tell FareWay "I'm meeting clients in Denver Tuesday and Phoenix Thursday, back home Friday," and it plans the whole trip: flights, hotel, rental car or rides, and getting to and from the airport. It compares the true total cost of each option, follows your preferences and your company's travel policy, and books only after you confirm. Every booking, card charge, receipt photo, and ride then lands in an expense report automatically, with a receipt on every line, ready for manager approval.

> **Status:** In active development. Phase 1 (expense core) is in progress.

## Planned features

- **Trip planning bot:** turns one sentence into complete trip plans, favoring nonstop flights and reasonable departure times and avoiding airlines you exclude
- **Whole-trip cost comparison:** for example, a hotel near the venue vs. a cheaper one plus a rental car and parking
- **Automatic expense capture:** bookings, linked cards, receipt photos, Uber/Lyft receipts, and mileage
- **Expense reports and approvals:** submit, manager review, send back for fixes, finance sign-off
- **Reports and forecasting:** monthly, quarterly, and yearly breakdowns, plus forecasts for upcoming quarters
- **Roles:** traveler, travel booker, manager, finance admin, owner

## How it's built

FareWay uses AI only where input is messy: understanding trip requests, reading receipts, and explaining recommendations. Everything else (searching, cost math, ranking, policy checks, approvals, reports) is regular, testable code.

Every AI feature is measured against a generated test company with known right answers, and an automated check blocks any change that makes accuracy worse.

## Tech stack

| Layer | Choice |
| --- | --- |
| Web app | React + TypeScript |
| Mobile app (planned) | React Native (Expo) |
| Backend | Python + FastAPI |
| Database | Postgres |
| AI | Claude (Anthropic API) |
| Travel booking | Duffel (test mode) |
| Card transactions | Plaid (sandbox) |
| Testing and CI | pytest, Vitest, GitHub Actions |

## Roadmap

1. Expense core: test company generator, expense checks, dashboard, scorecard *(in progress)*
2. Company structure: roles, approvals, notification emails
3. Trip planning bot: flights, hotels, cars
4. Getting spending in: cards, receipt photos, ride receipts, mileage
5. Expense reports and approvals
6. Reports and Wrapped summaries
7. Forecasting
8. Mobile app
9. Disruptions, savings, and meals
10. Group travel, per diems, and other company features

## Author

Built by [Ashcon](https://github.com/a-khouby).
