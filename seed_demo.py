"""
AgriTrace — demo data seeder (Phase 2).

Creates a demo farmer account, a few crops, sample harvest records and
sample market prices so the dashboard shows REAL database data.

Run once with:  python seed_demo.py

Demo login (for local testing only):
    Email:    demo@agritrace.in
    Password: demo1234

Safe to run more than once — existing rows are skipped.
"""

from datetime import date

from werkzeug.security import generate_password_hash

from database.db import execute_returning, fetch_one

DEMO_USER = {
    "full_name": "Meena Kumar",
    "email": "demo@agritrace.in",
    "password": "demo1234",
    "phone": "9876543210",
    "role": "farmer",
    "location": "Coimbatore, Tamil Nadu",
}

CROPS = [
    ("Tomato", "Vegetable", 7),
    ("Onion", "Vegetable", 30),
    ("Banana (Robusta)", "Fruit", 10),
    ("Turmeric", "Spice", 180),
    ("Coconut", "Plantation", 60),
]

# (crop_name, quantity, unit, harvest_date, grade, storage_type, storage_location, shelf_life_days, status)
HARVESTS = [
    ("Tomato", 320, "kg", date(2026, 11, 28), "A", "Cold room", "Farm godown, Coimbatore", 7, "available"),
    ("Banana (Robusta)", 450, "kg", date(2026, 11, 27), "A", "Shade storage", "Farm godown, Coimbatore", 10, "available"),
    ("Onion", 600, "kg", date(2026, 11, 25), "B", "Dry shed", "Farm godown, Coimbatore", 30, "reserved"),
    ("Turmeric", 180, "kg", date(2026, 11, 22), "A", "Dry shed", "Farm godown, Coimbatore", 180, "sold"),
    ("Coconut", 240, "pieces", date(2026, 11, 20), "B", "Open yard", "Farm godown, Coimbatore", 60, "available"),
]

MARKET_PRICES = [
    ("Tomato", "Coimbatore Uzhavar Sandhai", "Coimbatore", 28),
    ("Onion", "Gandhipuram Market", "Coimbatore", 42),
    ("Banana (Robusta)", "Mettupalayam Market", "Mettupalayam", 55),
    ("Turmeric", "Erode Market", "Erode", 118),
    ("Coconut", "Pollachi Market", "Pollachi", 14),
]

# Price history (for trend charts) — (crop, market, location, price, days_ago)
PRICE_HISTORY = [
    ("Tomato", "Coimbatore Uzhavar Sandhai", "Coimbatore", 24, 7),
    ("Tomato", "Coimbatore Uzhavar Sandhai", "Coimbatore", 26, 3),
    ("Tomato", "Gandhipuram Market", "Coimbatore", 25, 7),
    ("Tomato", "Gandhipuram Market", "Coimbatore", 27, 3),
    ("Onion", "Gandhipuram Market", "Coimbatore", 38, 7),
    ("Onion", "Gandhipuram Market", "Coimbatore", 40, 3),
    ("Turmeric", "Erode Market", "Erode", 105, 7),
    ("Turmeric", "Erode Market", "Erode", 112, 3),
]

DEMO_BUYER = {
    "full_name": "Hotel Annapoorna (Buyer)",
    "email": "buyer@agritrace.in",
    "password": "buyer1234",
    "phone": "9843000000",
    "role": "buyer",
    "location": "Coimbatore, Tamil Nadu",
}

BUYER_REQUESTS = [
    ("Tomato", 500, 30, "Gandhipuram, Coimbatore"),
    ("Banana (Robusta)", 800, 55, "Mettupalayam"),
    ("Coconut", 1000, 14, "Pollachi"),
]

DEMO_TRANSPORT = {
    "full_name": "Ravi Transport Services",
    "email": "transport@agritrace.in",
    "password": "transport1234",
    "phone": "9843100000",
    "role": "transport",
    "location": "Coimbatore, Tamil Nadu",
}


def get_or_create_user():
    """Return the demo user's id, creating the account if needed."""
    existing = fetch_one("SELECT user_id FROM users WHERE email = %s", (DEMO_USER["email"],))
    if existing:
        print(f"Demo user already exists (id={existing['user_id']})")
        return existing["user_id"]

    row = execute_returning(
        "INSERT INTO users (full_name, email, password_hash, phone, role, location) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id",
        (
            DEMO_USER["full_name"], DEMO_USER["email"],
            generate_password_hash(DEMO_USER["password"]),
            DEMO_USER["phone"], DEMO_USER["role"], DEMO_USER["location"],
        ),
    )
    print(f"Created demo user (id={row['user_id']})")
    return row["user_id"]


def get_or_create_user_from(data):
    """Generic version of get_or_create_user for any demo account."""
    existing = fetch_one("SELECT user_id FROM users WHERE email = %s", (data["email"],))
    if existing:
        print(f"User already exists: {data['email']} (id={existing['user_id']})")
        return existing["user_id"]
    row = execute_returning(
        "INSERT INTO users (full_name, email, password_hash, phone, role, location) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id",
        (
            data["full_name"], data["email"],
            generate_password_hash(data["password"]),
            data["phone"], data["role"], data["location"],
        ),
    )
    print(f"Created user: {data['email']} (id={row['user_id']})")
    return row["user_id"]


def get_or_create_crop(name, category, shelf_life):
    """Return the crop_id for a crop name, creating it if needed."""
    existing = fetch_one("SELECT crop_id FROM crops WHERE crop_name = %s", (name,))
    if existing:
        return existing["crop_id"]
    row = execute_returning(
        "INSERT INTO crops (crop_name, category, typical_shelf_life_days) "
        "VALUES (%s, %s, %s) RETURNING crop_id",
        (name, category, shelf_life),
    )
    print(f"Created crop: {name}")
    return row["crop_id"]


def main():
    user_id = get_or_create_user()

    crop_ids = {}
    for name, category, shelf_life in CROPS:
        crop_ids[name] = get_or_create_crop(name, category, shelf_life)

    # Harvest records — skip if this farmer already has records.
    existing_count = fetch_one(
        "SELECT COUNT(*) AS n FROM harvest_records WHERE farmer_id = %s", (user_id,)
    )["n"]
    if existing_count == 0:
        for crop_name, qty, unit, hdate, grade, stype, sloc, shelf, status in HARVESTS:
            execute_returning(
                "INSERT INTO harvest_records "
                "(farmer_id, crop_id, quantity, unit, harvest_date, quality_grade, "
                " storage_type, storage_location, expected_shelf_life, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING harvest_id",
                (user_id, crop_ids[crop_name], qty, unit, hdate, grade, stype, sloc, shelf, status),
            )
        print(f"Created {len(HARVESTS)} sample harvest records")
    else:
        print(f"Harvest records already exist ({existing_count}) — skipped")

    # Market prices — skip if any prices already exist.
    price_count = fetch_one("SELECT COUNT(*) AS n FROM market_prices")["n"]
    if price_count == 0:
        for crop_name, market, location, price in MARKET_PRICES:
            execute_returning(
                "INSERT INTO market_prices (crop_id, market_name, location, price_per_unit) "
                "VALUES (%s, %s, %s, %s) RETURNING price_id",
                (crop_ids[crop_name], market, location, price),
            )
        print(f"Created {len(MARKET_PRICES)} sample market prices")
    else:
        print(f"Market prices already exist ({price_count}) — skipped")

    # Price history (for trend charts) — insert only if missing.
    from datetime import timedelta
    for crop_name, market, location, price, days_ago in PRICE_HISTORY:
        recorded = date.today() - timedelta(days=days_ago)
        execute_returning(
            "INSERT INTO market_prices "
            "(crop_id, market_name, location, price_per_unit, recorded_date) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (crop_id, market_name, recorded_date) DO NOTHING "
            "RETURNING price_id",
            (crop_ids[crop_name], market, location, price, recorded),
        )
    print(f"Ensured {len(PRICE_HISTORY)} price-history rows")

    # Demo buyer + buyer requests.
    buyer_id = get_or_create_user_from(DEMO_BUYER)
    req_count = fetch_one(
        "SELECT COUNT(*) AS n FROM buyer_requests WHERE buyer_id = %s", (buyer_id,)
    )["n"]
    if req_count == 0:
        for crop_name, qty, offered, delivery in BUYER_REQUESTS:
            execute_returning(
                "INSERT INTO buyer_requests "
                "(buyer_id, crop_id, requested_quantity, offered_price, delivery_location) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING request_id",
                (buyer_id, crop_ids[crop_name], qty, offered, delivery),
            )
        print(f"Created {len(BUYER_REQUESTS)} sample buyer requests")
    else:
        print(f"Buyer requests already exist ({req_count}) — skipped")

    # Demo transport provider + profile + one sample transport request.
    transport_id = get_or_create_user_from(DEMO_TRANSPORT)
    profile = fetch_one(
        "SELECT provider_id FROM transport_providers WHERE user_id = %s", (transport_id,)
    )
    if profile is None:
        execute_returning(
            "INSERT INTO transport_providers "
            "(user_id, vehicle_type, capacity, availability, operating_location) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING provider_id",
            (transport_id, "Mini truck", 1000, True, "Coimbatore district"),
        )
        print("Created demo transport provider profile")
    req = fetch_one("SELECT COUNT(*) AS n FROM transport_requests")
    if req["n"] == 0:
        tomato = fetch_one(
            "SELECT harvest_id, quantity FROM harvest_records "
            "WHERE farmer_id = %s AND status = 'available' ORDER BY harvest_id LIMIT 1",
            (user_id,),
        )
        if tomato:
            execute_returning(
                "INSERT INTO transport_requests "
                "(harvest_id, pickup_location, destination, estimated_cost) "
                "VALUES (%s, %s, %s, %s) RETURNING transport_request_id",
                (tomato["harvest_id"], "Farm godown, Coimbatore",
                 "Gandhipuram Market, Coimbatore", float(tomato["quantity"]) * 3),
            )
            print("Created 1 sample transport request")
    else:
        print(f"Transport requests already exist ({req['n']}) — skipped")

    # Spoilage assessments for the demo farmer's harvests (rule-based model).
    from services.spoilage import assess_spoilage
    import json

    assessed = fetch_one("SELECT COUNT(*) AS n FROM spoilage_assessments")
    if assessed["n"] == 0:
        from database.db import fetch_all as _fetch_all

        rows = _fetch_all(
            "SELECT h.*, c.typical_shelf_life_days FROM harvest_records h "
            "JOIN crops c ON c.crop_id = h.crop_id WHERE h.farmer_id = %s",
            (user_id,),
        )
        for row in rows:
            result = assess_spoilage(row)
            execute_returning(
                "INSERT INTO spoilage_assessments "
                "(harvest_id, risk_score, risk_level, factors, recommendation) "
                "VALUES (%s, %s, %s, %s::jsonb, %s) RETURNING assessment_id",
                (row["harvest_id"], result["risk_score"], result["risk_level"],
                 json.dumps(result["factors"]), result["recommendation"]),
            )
        print(f"Created {len(rows)} sample spoilage assessments")
    else:
        print(f"Spoilage assessments already exist ({assessed['n']}) — skipped")

    print("\nDemo logins:")
    print(f"  Farmer:    {DEMO_USER['email']} / {DEMO_USER['password']}")
    print(f"  Buyer:     {DEMO_BUYER['email']} / {DEMO_BUYER['password']}")
    print(f"  Transport: {DEMO_TRANSPORT['email']} / {DEMO_TRANSPORT['password']}")


if __name__ == "__main__":
    main()
