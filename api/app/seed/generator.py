"""Generates a realistic fake company: employees, a year of trips, and their expenses.

About 6% of expenses have a problem planted on purpose (duplicates, over-limit hotels,
missing receipts, and so on). Each planted problem is recorded in an answer key so we
can measure how well the expense checker finds them.

The same seed always produces exactly the same company, so tests and scores are repeatable.
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.models import Company, Employee, Expense, PlantedIssue, Trip
from app.policy import DAILY_MEAL_CAP_CENTS, HOTEL_NIGHTLY_CAP_CENTS, RECEIPT_REQUIRED_CENTS

FIRST_NAMES = [
    "Maya", "Jordan", "Priya", "Marcus", "Elena", "Sam", "Aisha", "Diego", "Hannah", "Kenji",
    "Olivia", "Malik", "Sofia", "Ethan", "Leila", "Noah", "Grace", "Omar", "Chloe", "Ravi",
    "Nina", "Caleb", "Yara", "Lucas", "Tessa",
]
LAST_NAMES = [
    "Patel", "Nguyen", "Garcia", "Kim", "Okafor", "Rossi", "Cohen", "Silva", "Brooks", "Haddad",
    "Larsen", "Mendez", "Tanaka", "Reyes", "Foster", "Shah", "Morales", "Bennett", "Ali", "Novak",
    "Hughes", "Ortiz", "Wright", "Sato", "Price",
]

AIRLINES = ["United Airlines", "Delta Air Lines", "American Airlines", "Alaska Airlines", "Southwest Airlines"]
HOTELS = ["Hilton Garden Inn", "Marriott Courtyard", "Hyatt Place", "Kimpton", "Hampton Inn", "Westin"]
RIDES = ["Uber", "Lyft"]
RENTALS = ["Hertz", "Enterprise", "National"]
BREAKFAST = ["Blue Bottle Coffee", "Starbucks", "Peet's Coffee", "Hotel breakfast"]
LUNCH = ["Sweetgreen", "Chipotle", "Panera Bread", "Local deli"]
DINNER = ["The Capital Grille", "True Food Kitchen", "Local bistro", "Thai kitchen", "Hotel restaurant"]
CLIENT_DINNER = ["Ruth's Chris Steak House", "Del Frisco's", "Eddie V's"]
PERSONAL_MERCHANTS = [
    ("Sephora", "supplies"),
    ("Apple Store", "work stuff"),
    ("Nordstrom", "misc"),
    ("Spotify", "subscription"),
    ("Best Buy", "equipment"),
]
PURPOSES = [
    "Client meetings",
    "Quarterly business review",
    "Hospital account visits",
    "Trade show",
    "New account pitch",
    "Product training for customer staff",
]

HOME_CITY = "San Francisco"
DESTINATIONS = [c for c in HOTEL_NIGHTLY_CAP_CENTS if c != HOME_CITY]

PLANT_RATE = 0.06  # share of expenses that get a planted problem


@dataclass
class FakeCompany:
    company: Company
    employees: list[Employee] = field(default_factory=list)
    trips: list[Trip] = field(default_factory=list)
    expenses: list[Expense] = field(default_factory=list)
    issues: list[PlantedIssue] = field(default_factory=list)


class _Builder:
    def __init__(self, seed: int, year: int, reps: int):
        # Fake data only, never security: a seeded generator makes results repeatable.
        self.rng = random.Random(seed)  # nosec B311
        self.year = year
        self.reps = reps
        self.next_id = {"employee": 1, "trip": 1, "expense": 1, "issue": 1}
        self.out = FakeCompany(company=Company(id=1, name="Northwind Medical Supply", home_city=HOME_CITY))

    def _id(self, kind: str) -> int:
        value = self.next_id[kind]
        self.next_id[kind] += 1
        return value

    # ---------- people ----------

    def _person(self, role: str, department: str, manager_id: int | None) -> Employee:
        first = self.rng.choice(FIRST_NAMES)
        last = self.rng.choice(LAST_NAMES)
        emp_id = self._id("employee")
        employee = Employee(
            id=emp_id,
            company_id=1,
            name=f"{first} {last}",
            email=f"{first}.{last}.{emp_id}@northwind.example".lower(),
            role=role,
            department=department,
            manager_id=manager_id,
            home_city=HOME_CITY,
        )
        self.out.employees.append(employee)
        return employee

    def build_people(self) -> list[Employee]:
        owner = self._person("owner", "Executive", None)
        self._person("finance_admin", "Finance", owner.id)
        self._person("travel_booker", "Operations", owner.id)
        managers = [self._person("manager", "Sales", owner.id) for _ in range(3)]
        travelers = [
            self._person("traveler", "Sales", managers[i % len(managers)].id) for i in range(self.reps)
        ]
        return travelers + managers  # managers travel too

    # ---------- money helpers ----------

    def _cents(self, low: float, high: float) -> int:
        return int(round(self.rng.uniform(low, high), 2) * 100)

    def _expense(self, emp: Employee, trip: Trip | None, day: date, merchant: str, category: str,
                 cents: int, city: str, memo: str = "") -> Expense:
        expense = Expense(
            id=self._id("expense"),
            company_id=1,
            employee_id=emp.id,
            trip_id=trip.id if trip else None,
            date=day,
            merchant=merchant,
            category=category,
            amount_cents=cents,
            city=city,
            has_receipt=True,
            memo=memo,
            payment_method="company_card" if self.rng.random() < 0.8 else "personal_card",
        )
        self.out.expenses.append(expense)
        return expense

    # ---------- trips ----------

    def build_trip(self, emp: Employee, start: date) -> None:
        cities = self.rng.sample(DESTINATIONS, k=1 if self.rng.random() < 0.7 else 2)
        nights_per_city = [self.rng.randint(1, 2) for _ in cities]
        end = start + timedelta(days=sum(nights_per_city))
        trip = Trip(
            id=self._id("trip"),
            company_id=1,
            employee_id=emp.id,
            purpose=self.rng.choice(PURPOSES),
            cities=",".join(cities),
            start_date=start,
            end_date=end,
        )
        self.out.trips.append(trip)

        airline = self.rng.choice(AIRLINES)
        # Ride from home to the airport, then the first flight
        self._expense(emp, trip, start, self.rng.choice(RIDES), "ground", self._cents(28, 55), HOME_CITY,
                      "Home to SFO")
        route = [HOME_CITY] + cities + [HOME_CITY]
        day = start
        for i, city in enumerate(cities):
            self._expense(emp, trip, day, airline, "airfare", self._cents(140, 420), route[i],
                          f"{route[i]} to {city}")
            self._expense(emp, trip, day, self.rng.choice(RIDES), "ground", self._cents(22, 60), city,
                          "Airport to hotel")
            hotel = self.rng.choice(HOTELS)
            cap = HOTEL_NIGHTLY_CAP_CENTS[city]
            use_car = self.rng.random() < 0.25
            if use_car:
                nights = nights_per_city[i]
                self._expense(emp, trip, day, self.rng.choice(RENTALS), "car_rental",
                              nights * self._cents(55, 85), city, f"Rental car, {nights} days")
            for night in range(nights_per_city[i]):
                night_day = day + timedelta(days=night)
                rate = self.rng.randint(int(cap * 0.6), int(cap * 0.95))
                self._expense(emp, trip, night_day, f"{hotel} {city}", "lodging", rate, city,
                              f"Night {night + 1}")
                self._meals_for_day(emp, trip, night_day, city)
            if self.rng.random() < 0.3:
                self._expense(emp, trip, day, self.rng.choice(CLIENT_DINNER), "client_entertainment",
                              self._cents(180, 420), city, "Dinner with client team (3 attendees)")
            day += timedelta(days=nights_per_city[i])
        # Last flight home, ride home from the airport
        self._expense(emp, trip, end, airline, "airfare", self._cents(140, 420), cities[-1],
                      f"{cities[-1]} to {HOME_CITY}")
        self._expense(emp, trip, end, self.rng.choice(RIDES), "ground", self._cents(28, 55), HOME_CITY,
                      "SFO to home")

    def _meals_for_day(self, emp: Employee, trip: Trip, day: date, city: str) -> None:
        # Three meals that together stay under the daily cap
        breakfast = self._cents(6, 14)
        lunch = self._cents(12, 22)
        dinner_max = (DAILY_MEAL_CAP_CENTS - breakfast - lunch) / 100 - 1
        dinner = self._cents(18, max(19, dinner_max))
        for merchant_list, cents, label in (
            (BREAKFAST, breakfast, "Breakfast"),
            (LUNCH, lunch, "Lunch"),
            (DINNER, dinner, "Dinner"),
        ):
            self._expense(emp, trip, day, self.rng.choice(merchant_list), "meals", cents, city, label)

    # ---------- planted problems ----------

    def _record(self, expense: Expense, issue_type: str, note: str) -> None:
        self.out.issues.append(
            PlantedIssue(id=self._id("issue"), expense_id=expense.id, issue_type=issue_type, note=note)
        )

    def plant_issues(self) -> None:
        trips_by_id = {t.id: t for t in self.out.trips}
        clean = list(self.out.expenses)
        count = int(len(clean) * PLANT_RATE)
        kinds = ["duplicate", "hotel_over_cap", "meal_over_cap", "missing_receipt", "outside_trip", "personal"]
        used: set[int] = set()

        for i in range(count):
            kind = kinds[i % len(kinds)]
            candidates = [e for e in clean if e.id not in used and self._fits(kind, e)]
            original = self.rng.choice(candidates)
            used.add(original.id)
            trip = trips_by_id.get(original.trip_id)

            if kind == "duplicate":
                copy = self._clone(original)
                self._record(copy, kind, f"Second copy of expense {original.id}")
            elif kind == "hotel_over_cap":
                cap = HOTEL_NIGHTLY_CAP_CENTS[original.city]
                original.amount_cents = int(cap * self.rng.uniform(1.15, 1.6))
                self._record(original, kind, f"Rate is above the {original.city} cap of ${cap // 100}")
            elif kind == "meal_over_cap":
                original.amount_cents += self._cents(60, 140)
                self._record(original, kind, "Pushes the day's meals over the daily limit")
            elif kind == "missing_receipt":
                original.has_receipt = False
                self._record(original, kind, "Needs a receipt but none was attached")
            elif kind == "outside_trip":
                if trip is None:
                    raise ValueError(f"Expense {original.id} has no trip")
                original.date = trip.end_date + timedelta(days=self.rng.randint(3, 9))
                self._record(original, kind, f"Dated after the trip ended on {trip.end_date}")
            elif kind == "personal":
                merchant, memo = self.rng.choice(PERSONAL_MERCHANTS)
                original.merchant = merchant
                original.category = "other"
                original.memo = memo
                original.amount_cents = self._cents(35, 260)
                self._record(original, kind, f"{merchant} purchase with a vague memo")

    @staticmethod
    def _fits(kind: str, e: Expense) -> bool:
        if kind == "hotel_over_cap":
            return e.category == "lodging"
        if kind == "meal_over_cap":
            return e.category == "meals" and e.memo == "Dinner"
        if kind == "missing_receipt":
            return e.amount_cents >= RECEIPT_REQUIRED_CENTS and e.category != "airfare"
        if kind == "outside_trip":
            return e.category in ("meals", "ground") and e.trip_id is not None
        if kind == "personal":
            return e.category == "meals"
        return e.category in ("meals", "ground", "lodging")  # duplicate

    def _clone(self, e: Expense) -> Expense:
        copy = Expense(
            id=self._id("expense"),
            company_id=e.company_id,
            employee_id=e.employee_id,
            trip_id=e.trip_id,
            date=e.date,
            merchant=e.merchant,
            category=e.category,
            amount_cents=e.amount_cents,
            city=e.city,
            has_receipt=e.has_receipt,
            memo=e.memo,
            payment_method=e.payment_method,
        )
        self.out.expenses.append(copy)
        return copy

    # ---------- the whole year ----------

    def build(self) -> FakeCompany:
        travelers = self.build_people()
        for emp in travelers:
            trip_count = self.rng.randint(6, 12)
            # Spread trips across the year on weekdays, never overlapping
            starts = sorted(self.rng.sample(range(5, 350), trip_count))
            last_end = date(self.year, 1, 1)
            for offset in starts:
                start = date(self.year, 1, 1) + timedelta(days=offset)
                while start.weekday() >= 5:  # move weekend starts to Monday
                    start += timedelta(days=1)
                if start <= last_end + timedelta(days=3) or start.year != self.year:
                    continue
                self.build_trip(emp, start)
                last_end = self.out.trips[-1].end_date
        self.plant_issues()
        self.out.expenses.sort(key=lambda e: (e.date, e.id))
        return self.out


def generate_company(seed: int = 42, year: int = 2026, reps: int = 15) -> FakeCompany:
    """Build a fake company with a year of travel. Same seed, same company."""
    return _Builder(seed, year, reps).build()
