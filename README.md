# FareWay

Travel planning and expense reporting for people who travel for work.

**Status:** in development (Phase 1: expense core)

## How it works

![How FareWay works: architecture, booking a trip, and the expense report flow](docs/images/how-it-works.png)

Green boxes are regular code, blue boxes are AI (Claude), and gray boxes are people, the apps, and outside services.

## Trip planning

- Plans a full trip from one request: flights, hotel, rental car or rides, and travel between home and the airport
- Compares the total cost of each trip option, not just the ticket price
- Weighs hotel location against meeting and venue locations (for example, a hotel near the venue vs. a cheaper one plus a car and parking)
- Prefers nonstop flights
- Books reasonable departure times and avoids early-morning flights
- Does not default to budget airlines just because they are cheaper
- Saves TSA PreCheck (Known Traveler Number), CLEAR membership, and frequent flyer numbers in Settings, to be added to bookings later. Numbers are encrypted and only the last 4 characters are ever shown
- Books seats to match each traveler's saved preferences in Settings: window, aisle, or no preference; exit rows; sitting toward the front; and avoiding flights where only middle seats are left
- Lets travelers choose between cheapest, refundable, or same-day-change fares
- Follows company travel policy and each traveler's preferences
- Every plan names the airline for each flight, and the hotel's name and address
- Each part of a plan expands to show full details: flight numbers, times, seats, check-in and check-out, cancellation rules, and confirmation numbers
- Books only after the traveler confirms

## Expense capture

- Bookings are added to expenses automatically
- Travelers can link their own cards or use the company card
- Receipt photos taken on a phone are read and added to the expense report
- Bulk upload: drag and drop up to 25 receipts at once (JPEG, PNG, HEIC from iPhones, WebP, or PDF), or a CSV or Excel spreadsheet. Each photo or row becomes a draft expense to check and confirm. Claude reads the merchant, date, total, and category from photos when an API key is set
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

These steps are written for a Mac. You only do the one-time setup once.

### One-time setup

**1. Install the tools**

| Tool | What it's for | How to get it |
| --- | --- | --- |
| Git | Downloading the code | Run `git --version` in Terminal. If it's missing, macOS offers to install it. |
| Docker Desktop | Runs the Postgres database in a container, so you don't install Postgres yourself | Download from [docker.com](https://www.docker.com/products/docker-desktop/). Pick **Apple silicon** for M-series Macs, **Intel** otherwise. Drag it into Applications. |
| Python 3.12 or newer | Runs the API | Download from [python.org](https://www.python.org/downloads/), or `brew install python` |
| Node.js 22 (LTS) | Runs the web app | Download the LTS version from [nodejs.org](https://nodejs.org/), or `brew install node` |

Open Docker Desktop once from Applications, accept the terms, and skip signing in. It's ready when the whale icon in the menu bar stops moving. Leave it running in the background.

Check that everything is installed (open a new Terminal window first):

```bash
git --version
docker --version
python3 --version
node --version
```

**2. Download the code**

```bash
git clone https://github.com/a-khouby/FareWay.git
cd FareWay
```

**3. Set up the API's Python packages**

This makes a private folder for the project's packages (`.venv`), turns it on (your prompt then starts with `(.venv)`), and installs the packages.

```bash
cd api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..
```

**4. Set up the web app's packages**

```bash
cd web
npm install
cd ..
```

**5. Add your keys (optional)**

FareWay runs without any keys. Keys turn on extra features, and they live in a `.env` file in the `FareWay` folder, which git ignores, so they never get committed.

```bash
cp .env.example .env
open -e .env
```

Fill in the lines you want, then save:

| Line in `.env` | What it turns on | Where to get it |
| --- | --- | --- |
| `ANTHROPIC_API_KEY=` | Reading typed trips and receipt photos, and the AI second opinion | [console.anthropic.com](https://console.anthropic.com) |
| `DUFFEL_API_KEY=` | Live test flights and booking in **Trips** | [app.duffel.com](https://app.duffel.com), in test mode. Must start with `duffel_test_` |

Run these from the `FareWay` folder, not `api`. Restart the API after changing `.env`. If you already have a `.env`, skip the `cp` line so you don't overwrite it.

### Every time you run the app

You need two Terminal windows, both starting in the `FareWay` folder you cloned.

**Terminal 1: database and API**

Start the database (Docker Desktop must be open), turn on the Python sandbox, load the demo company, and start the API. You only need `python -m app.seed` the first time, or to reset the demo data.

```bash
docker compose up -d
cd api
source .venv/bin/activate
python -m app.seed
uvicorn app.main:app --reload --no-server-header
```

Leave this window running.

**Terminal 2: web app**

```bash
cd web
npm run dev
```

Leave this one running too, then open:

- http://localhost:5173 for the landing page
- http://localhost:5173/app for the app (the sidebar shows **Connected** when the API and database are working)
- http://localhost:8000/docs to see and try every API endpoint

### Stopping and updating

- Stop the API or web app: press `Ctrl + C` in its Terminal window
- Stop the database: `docker compose down` (your data is kept for next time)
- Get the latest code: `git pull` in the `FareWay` folder, then rerun `pip install -r requirements.txt` (in `api`, with `.venv` on) and `npm install` (in `web`) in case packages changed
- If an update adds new database tables (like Traveler details did), run `python -m app.seed` in `api` once. This resets the demo data, including any test trips and traveler details you saved

### Running the tests

```bash
cd api
source .venv/bin/activate
python -m pytest
```

### Troubleshooting

| Problem | Fix |
| --- | --- |
| `zsh: command not found: docker` | Make sure Docker Desktop is open and fully started, then quit Terminal (`Cmd + Q`) and open a new one. If it still fails, run `export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"` and try again. |
| `Cannot connect to the Docker daemon` | Docker Desktop isn't running. Open it and wait for the whale icon to stop moving. |
| `ModuleNotFoundError` or `uvicorn: command not found` | The Python sandbox isn't on, or new packages were added since you last installed. Inside the `api` folder, run `source .venv/bin/activate`, then `pip install -r requirements.txt`. |
| `duplicate key value violates unique constraint "expenses_pkey"` when adding an expense | Your demo data was loaded before a fix. Run `python -m app.seed` in the `api` folder once to reload it. |
| `zsh: number expected` or `command not found: #` | You pasted a comment line. Paste only the commands, one at a time. |
| `connection refused` on port 5432 | The database isn't running. Run `docker compose up -d` in the `FareWay` folder. |
| Sidebar says **Connection problem** | The API isn't running. Start it in Terminal 1. |
| Dashboard says it couldn't load data | Run `python -m app.seed` in the `api` folder. |
| Settings won't load **Traveler details**, or **Book trip** shows an error right away | The new table isn't in your database yet. Run `python -m app.seed` in the `api` folder, then restart the API. |
| Trips badge says **Test inventory** even though you added a Duffel token | The API was started before the token was added. Stop it with `Ctrl + C` and start it again. Check the line is `DUFFEL_API_KEY=duffel_test_...` with no quotes or spaces. |
| "Only Duffel test tokens (duffel_test_...) are allowed." | You used a live token. Switch Duffel's dashboard to test mode and make a test token. |
| "Duffel didn't accept the token." | The token was revoked or copied wrong. Make a new test token in Duffel and replace the line in `.env`. |
| "A flight's price went up since the plan was built." | Nothing was booked. Click **Build plan** again for fresh prices, then book. |
| "That flight isn't available anymore." | Duffel offers expire after a short time. Click **Build plan** again. |
| `Port 5432 is already in use` | Another Postgres is running on your Mac. Stop it, or change `"5432:5432"` to `"5433:5432"` in `docker-compose.yml` and set `DATABASE_URL` to use port 5433. |

## Trip planning and booking

Click **Trips** in the app. Type a request like "Denver Tuesday, Phoenix Thursday, home Friday" and click **Read my trip**, and Claude fills in the trip form (cities and meeting dates). You can also fill in the form yourself. Then **Build plan** puts together flights, hotels, and rides with regular code:

- Flies you in the day before each meeting, or that evening when meetings are on back-to-back days
- No flights before 8 AM, prefers nonstops, and skips budget airlines and middle-seat-only flights when there's a better option
- Uses your seat preferences, and prefers airlines where you have a frequent flyer number
- Compares hotels by total cost, including rides or a rental car and the time it takes to get to your meeting, and stays under the company's nightly limit
- Lets you switch between cheapest, free-change, and refundable fares
- Explains each choice ("skipped a $84 cheaper flight that leaves at 6 AM")

### Booking with Duffel (test mode)

With a Duffel **test** token in `.env` (in the `FareWay` folder), plans use real test flights from Duffel and you can book them. No real tickets are issued and no money moves.

1. Get a test token at app.duffel.com (turn on test mode, then Developers, then Access tokens). It starts with `duffel_test_`
2. Add it to `.env` in the `FareWay` folder:
   ```
   DUFFEL_API_KEY=your_test_token
   ```
3. Restart the API
4. In **Settings**, fill in **Traveler details** (name as on your ID, date of birth, phone, email). Airlines need these to issue a ticket
5. In **Trips**, click **Build plan**, then **Book trip**, then **Yes, book it**

What happens when you book:

- FareWay checks each price again first, and stops without booking anything if a fare went up more than 5%
- Each flight gets a Duffel booking reference, shown in the app
- Each flight is added to your expenses as airfare, with the booking reference in the memo
- Hotels and rides are still estimates and aren't booked yet

Good to know:

- FareWay refuses live tokens (`duffel_live_`) so it can never book a real ticket
- Duffel's test airline is "Duffel Airways" (code ZZ), so you'll see it next to real airline names
- If Duffel is down or the token is missing, plans fall back to the built-in test inventory and **Book trip** stays off
- Seats shown are the ones FareWay would pick. Reserving the exact seat comes in a later update

## AI second opinion

The expense rules flag clear problems on their own. For judgment calls, like a $90 Best Buy charge with the memo "work stuff", managers can click **Ask AI for a second opinion**. Claude (Haiku) looks at the expense and its trip and answers *looks like business*, *looks personal*, or *needs more information*, with a one-line reason.

- The AI only suggests. It never approves, rejects, or changes an expense.
- Only judgment calls are sent: expenses flagged as possible personal use, or with a vague memo. Clear-cut expenses are never sent.
- No names, emails, or card details are sent, only the expense and its trip's purpose, cities, and dates.
- Merchant names and memos are treated as untrusted text, and answers must match a fixed format or they're thrown away.
- Each answer is saved, so looking at the same expense again costs nothing.

To turn it on, copy `.env.example` to `.env` in the FareWay folder and add your key from [console.anthropic.com](https://console.anthropic.com/), or run `export ANTHROPIC_API_KEY=your-key` before starting the API. Without a key, the app works normally and the button says AI review is off.

To measure it, run `python -m app.ai.evaluate` in the `api` folder. It reviews 20 planted personal purchases and 20 real business expenses with vague memos, and reports how many personal ones it caught and how many business ones it wrongly accused. See [docs/ai-review.md](docs/ai-review.md).

## Demo data

`python -m app.seed` creates a fake company, Northwind Medical Supply: 21 employees across every role and a full year of travel (about 140 trips and 2,000 expenses). About 6% of expenses have a problem planted on purpose, such as duplicates, hotels over the nightly limit, missing receipts, expenses outside the trip, and personal purchases. The planted problems are saved as an answer key, which is used to score how well FareWay's expense checks catch them. The same seed always produces the same company, so scores are repeatable.

## Security

- Built against the OWASP Top 10:2025, with automated security tests
- Follows SOC 2 practices (see the [control checklist](docs/soc2-controls.md))
- See [SECURITY.md](SECURITY.md) for details and how to report a vulnerability

## Roadmap

- [ ] Expense core: test company, expense checks, dashboard, scorecard
- [ ] Roles, approvals, and email notifications
- [ ] Trip planning: flights, hotels, cars (flight planning and Duffel test-mode booking built; hotel booking and seat reservations next)
- [ ] Expense capture: cards, receipt photos, bulk upload, rides, mileage
- [ ] Expense report submission and review
- [ ] Spending reports and Wrapped summaries
- [ ] Forecasting
- [ ] Mobile app
- [ ] Disruption handling and meals
- [ ] Group travel and per diems

## Author

[Ashcon](https://github.com/a-khouby)
