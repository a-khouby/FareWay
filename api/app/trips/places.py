"""Cities FareWay can plan trips to for now, with their main airport.

Each city's hotel limit comes from the company policy (app/policy.py).
"""

AIRPORTS = {
    "San Francisco": "SFO",
    "Denver": "DEN",
    "Phoenix": "PHX",
    "Chicago": "ORD",
    "New York": "JFK",
    "Boston": "BOS",
    "Seattle": "SEA",
    "Austin": "AUS",
    "Atlanta": "ATL",
    "Dallas": "DFW",
}

# Rough flying time between airports, in minutes, for the simulated flights.
_COORDS = {  # (latitude, longitude)
    "SFO": (37.6, -122.4), "DEN": (39.9, -104.7), "PHX": (33.4, -112.0), "ORD": (41.98, -87.9),
    "JFK": (40.6, -73.8), "BOS": (42.4, -71.0), "SEA": (47.4, -122.3), "AUS": (30.2, -97.7),
    "ATL": (33.6, -84.4), "DFW": (32.9, -97.0),
}

# Hours ahead of San Francisco in winter, for local arrival times.
TZ_OFFSET_FROM_PT = {
    "SFO": 0, "SEA": 0, "DEN": 1, "PHX": 1, "ORD": 2, "AUS": 2, "DFW": 2, "JFK": 3, "BOS": 3, "ATL": 3,
}


def miles_between(a: str, b: str) -> float:
    from math import asin, cos, radians, sin, sqrt

    (la1, lo1), (la2, lo2) = _COORDS[a], _COORDS[b]
    dla, dlo = radians(la2 - la1), radians(lo2 - lo1)
    h = sin(dla / 2) ** 2 + cos(radians(la1)) * cos(radians(la2)) * sin(dlo / 2) ** 2
    return 3959 * 2 * asin(sqrt(h))


def flight_minutes(a: str, b: str) -> int:
    return int(40 + miles_between(a, b) / 8.0)  # ~480 mph plus taxi and climb
