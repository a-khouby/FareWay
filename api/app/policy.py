"""The company travel policy, as plain data.

The fake company generator uses these limits to create both clean expenses and
expenses that break the rules on purpose. The expense checker (next step) will use
the same limits to find the problems.
"""

# Highest allowed hotel price per night, in cents, by city.
HOTEL_NIGHTLY_CAP_CENTS = {
    "San Francisco": 30000,
    "New York": 32500,
    "Boston": 29000,
    "Seattle": 26000,
    "Chicago": 25000,
    "Denver": 22000,
    "Austin": 22000,
    "Atlanta": 21000,
    "Dallas": 21000,
    "Phoenix": 20000,
}

# Total meals per traveler per day (not counting client entertainment), in cents.
DAILY_MEAL_CAP_CENTS = 7500

# Any expense at or above this amount needs a receipt.
RECEIPT_REQUIRED_CENTS = 7500

# Categories that are fine on a work trip.
ALLOWED_CATEGORIES = {
    "airfare",
    "lodging",
    "ground",
    "meals",
    "client_entertainment",
    "car_rental",
}

# Every kind of problem the generator can plant, with a plain-English description.
ISSUE_TYPES = {
    "duplicate": "The same charge was submitted twice.",
    "hotel_over_cap": "Hotel nightly rate is above the city's limit.",
    "meal_over_cap": "Meals for the day are above the daily limit.",
    "missing_receipt": "Expense needs a receipt but doesn't have one.",
    "outside_trip": "Expense date falls outside the trip it's attached to.",
    "personal": "Looks like a personal purchase, not a business expense.",
}
