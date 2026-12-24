"""
AgriTrace — main routes.

Public pages: 3D animated welcome landing page (/) + health check (/health).
Protected page: role-specific dashboard (/dashboard) for farmer, buyer,
transport, and admin categories, backed by live PostgreSQL data with safe
demo fallbacks when the database is unavailable.
"""

from flask import Blueprint, jsonify, render_template

from database.db import DatabaseUnavailable, check_database, fetch_all, fetch_one
from routes.auth import get_current_user, login_required

main_bp = Blueprint("main", __name__)


# ── Demo fallback data (used only if PostgreSQL is unreachable) ─────────────
DEMO_MARKET_PRICES = [
    {"crop": "Tomato", "market": "Coimbatore Uzhavar Sandhai", "price": "₹28/kg", "trend": "+6%"},
    {"crop": "Onion", "market": "Gandhipuram Market", "price": "₹42/kg", "trend": "+2%"},
    {"crop": "Banana (Robusta)", "market": "Mettupalayam Market", "price": "₹55/dozen", "trend": "-3%"},
    {"crop": "Turmeric", "market": "Erode Market", "price": "₹118/kg", "trend": "+9%"},
    {"crop": "Coconut", "market": "Pollachi Market", "price": "₹14/piece", "trend": "0%"},
]

DEMO_HARVESTS = [
    {"id": "H-1042", "crop": "Tomato", "quantity": "320 kg", "date": "28 Nov 2026", "storage": "Cold room", "status": "Available"},
    {"id": "H-1041", "crop": "Banana (Robusta)", "quantity": "450 kg", "date": "27 Nov 2026", "storage": "Shade storage", "status": "Available"},
    {"id": "H-1039", "crop": "Onion", "quantity": "600 kg", "date": "25 Nov 2026", "storage": "Dry shed", "status": "Reserved"},
    {"id": "H-1036", "crop": "Turmeric", "quantity": "180 kg", "date": "22 Nov 2026", "storage": "Dry shed", "status": "Sold"},
]


def _fmt_qty(value):
    """320.00 -> '320', 320.50 -> '320.5' (NUMERIC comes back as Decimal)."""
    number = float(value)
    return str(int(number)) if number.is_integer() else str(number)


def _risk_summary(avg_risk):
    """Convert numeric average spoilage risk score to (percent, label)."""
    if avg_risk is None:
        return None, "No assessments yet"
    risk_percent = round(float(avg_risk))
    risk_level = (
        "Low" if risk_percent < 25 else
        "Medium" if risk_percent < 50 else
        "High" if risk_percent < 75 else "Critical"
    )
    return risk_percent, risk_level


def _fetch_market_prices():
    """Fetch latest market prices with percentage trend vs prior observation."""
    price_rows = fetch_all(
        "SELECT crop_name, market_name, price_per_unit, recorded_date FROM ("
        "  SELECT c.crop_name, p.market_name, p.price_per_unit, p.recorded_date, "
        "         ROW_NUMBER() OVER (PARTITION BY p.crop_id, p.market_name "
        "                          ORDER BY p.recorded_date DESC) AS rn "
        "  FROM market_prices p JOIN crops c ON c.crop_id = p.crop_id"
        ") latest WHERE rn <= 2 ORDER BY crop_name, market_name, recorded_date DESC"
    )
    latest_by_key = {}
    for row in price_rows:
        key = (row["crop_name"], row["market_name"])
        latest_by_key.setdefault(key, []).append(row)

    market_prices = []
    for (crop_name, market_name), entries in latest_by_key.items():
        latest = entries[0]
        trend = "0%"
        if len(entries) > 1:
            prev = float(entries[1]["price_per_unit"])
            curr = float(latest["price_per_unit"])
            if prev > 0:
                pct = round((curr - prev) / prev * 100)
                trend = f"{pct:+d}%" if pct != 0 else "0%"
        market_prices.append({
            "crop": crop_name,
            "market": market_name,
            "price": f"₹{_fmt_qty(latest['price_per_unit'])}/kg",
            "trend": trend,
        })
    market_prices = market_prices[:6] or DEMO_MARKET_PRICES
    prices_source = "live" if market_prices and market_prices != DEMO_MARKET_PRICES else "demo"
    return market_prices, prices_source


def _farmer_dashboard_context(user):
    """Build Farmer (produce seller) dashboard context."""
    try:
        totals = fetch_one(
            "SELECT "
            "COALESCE(SUM(quantity), 0) AS total_kg, "
            "COALESCE(SUM(quantity) FILTER (WHERE status = 'available'), 0) AS available_kg "
            "FROM harvest_records WHERE farmer_id = %s",
            (user["user_id"],),
        )
        requests_row = fetch_one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(requested_quantity), 0) AS demand_kg "
            "FROM buyer_requests WHERE request_status = 'open'"
        )
        risk_row = fetch_one(
            "SELECT AVG(latest.risk_score) AS avg_score FROM ("
            "  SELECT DISTINCT ON (s.harvest_id) s.risk_score "
            "  FROM spoilage_assessments s "
            "  JOIN harvest_records h ON h.harvest_id = s.harvest_id "
            "  WHERE h.farmer_id = %s "
            "  ORDER BY s.harvest_id, s.assessment_date DESC, s.assessment_id DESC"
            ") latest",
            (user["user_id"],),
        )
        harvest_rows = fetch_all(
            "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, "
            "h.storage_type, h.status, c.crop_name "
            "FROM harvest_records h JOIN crops c ON c.crop_id = h.crop_id "
            "WHERE h.farmer_id = %s "
            "ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 5",
            (user["user_id"],),
        )
        buyer_demand = fetch_all(
            "SELECT r.request_id, c.crop_name, r.requested_quantity, r.offered_price, "
            "r.delivery_location, u.full_name AS buyer_name "
            "FROM buyer_requests r "
            "JOIN crops c ON c.crop_id = r.crop_id "
            "JOIN users u ON u.user_id = r.buyer_id "
            "WHERE r.request_status = 'open' "
            "ORDER BY r.created_at DESC LIMIT 5"
        )
        market_prices, prices_source = _fetch_market_prices()
    except DatabaseUnavailable:
        return {
            "user": user,
            "data_source": "demo",
            "prices_source": "demo",
            "kpis": {
                "total_produce_kg": 1240,
                "available_inventory_kg": 860,
                "active_buyer_requests": 12,
                "demand_kg": 2300,
                "spoilage_risk_percent": 34,
                "spoilage_risk_level": "Medium",
            },
            "harvests": DEMO_HARVESTS,
            "buyer_demand": [],
            "market_prices": DEMO_MARKET_PRICES,
            "activity": [{"text": "Database unreachable — showing demo fallback.", "time": "—"}],
        }

    risk_percent, risk_level = _risk_summary(risk_row["avg_score"])
    harvests = [
        {
            "id": f"H-{row['harvest_id']}",
            "harvest_id": row["harvest_id"],
            "crop": row["crop_name"],
            "quantity": f"{_fmt_qty(row['quantity'])} {row['unit']}",
            "date": row["harvest_date"].strftime("%d %b %Y"),
            "storage": row["storage_type"] or "—",
            "status": row["status"].capitalize(),
        }
        for row in harvest_rows
    ]
    activity = [
        {
            "text": f"Harvest H-{row['harvest_id']} ({row['crop_name']}, {_fmt_qty(row['quantity'])} {row['unit']}) — {row['status']}",
            "time": row["harvest_date"].strftime("%d %b %Y"),
        }
        for row in harvest_rows[:4]
    ] or [{"text": "No harvest records yet. Add your first harvest to get started.", "time": "—"}]

    return {
        "user": user,
        "data_source": "live",
        "prices_source": prices_source,
        "kpis": {
            "total_produce_kg": int(totals["total_kg"]),
            "available_inventory_kg": int(totals["available_kg"]),
            "active_buyer_requests": int(requests_row["n"]),
            "demand_kg": int(requests_row["demand_kg"]),
            "spoilage_risk_percent": risk_percent,
            "spoilage_risk_level": risk_level,
        },
        "harvests": harvests,
        "buyer_demand": buyer_demand,
        "market_prices": market_prices,
        "activity": activity,
    }


def _buyer_dashboard_context(user):
    """Build Buyer dashboard context."""
    try:
        buyer_stats = fetch_one(
            "SELECT "
            "COUNT(*) FILTER (WHERE request_status IN ('open', 'matched')) AS active_count, "
            "COALESCE(SUM(requested_quantity) FILTER (WHERE request_status IN ('open', 'matched')), 0) AS requested_kg, "
            "COUNT(*) FILTER (WHERE request_status = 'fulfilled') AS fulfilled_count "
            "FROM buyer_requests WHERE buyer_id = %s",
            (user["user_id"],),
        )
        supply_row = fetch_one(
            "SELECT COALESCE(SUM(quantity), 0) AS available_kg, COUNT(*) AS batches "
            "FROM harvest_records WHERE status = 'available'"
        )
        my_requests = fetch_all(
            "SELECT r.request_id, c.crop_name, r.requested_quantity, r.offered_price, "
            "r.delivery_location, r.request_status, r.created_at "
            "FROM buyer_requests r JOIN crops c ON c.crop_id = r.crop_id "
            "WHERE r.buyer_id = %s ORDER BY r.created_at DESC LIMIT 6",
            (user["user_id"],),
        )
        available_supply = fetch_all(
            "SELECT h.harvest_id, c.crop_name, h.quantity, h.unit, h.quality_grade, "
            "h.storage_type, h.storage_location, u.full_name AS farmer_name "
            "FROM harvest_records h "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "JOIN users u ON u.user_id = h.farmer_id "
            "WHERE h.status = 'available' "
            "ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 6"
        )
        market_prices, prices_source = _fetch_market_prices()
    except DatabaseUnavailable:
        return {
            "user": user,
            "data_source": "demo",
            "prices_source": "demo",
            "kpis": {
                "active_requests": 0,
                "requested_kg": 0,
                "fulfilled_orders": 0,
                "available_supply_kg": 0,
                "available_batches": 0,
            },
            "my_requests": [],
            "available_supply": [],
            "market_prices": DEMO_MARKET_PRICES,
            "activity": [{"text": "Database unreachable — unable to load live buyer data.", "time": "—"}],
        }

    activity = [
        {
            "text": f"Request B-{r['request_id']}: {r['crop_name']} ({_fmt_qty(r['requested_quantity'])} kg) — {r['request_status']}",
            "time": r["created_at"].strftime("%d %b %Y"),
        }
        for r in my_requests[:4]
    ] or [{"text": "No buyer requests posted yet. Post a request to reach farmers.", "time": "—"}]

    return {
        "user": user,
        "data_source": "live",
        "prices_source": prices_source,
        "kpis": {
            "active_requests": int(buyer_stats["active_count"]),
            "requested_kg": int(buyer_stats["requested_kg"]),
            "fulfilled_orders": int(buyer_stats["fulfilled_count"]),
            "available_supply_kg": int(supply_row["available_kg"]),
            "available_batches": int(supply_row["batches"]),
        },
        "my_requests": my_requests,
        "available_supply": available_supply,
        "market_prices": market_prices,
        "activity": activity,
    }


def _transport_dashboard_context(user):
    """Build Transport Provider dashboard context."""
    try:
        profile = fetch_one(
            "SELECT * FROM transport_providers WHERE user_id = %s",
            (user["user_id"],),
        )
        provider_id = profile["provider_id"] if profile else -1
        stats = fetch_one(
            "SELECT "
            "(SELECT COUNT(*) FROM transport_requests WHERE status = 'requested') AS open_pickups, "
            "COUNT(*) FILTER (WHERE provider_id = %s AND status IN ('accepted', 'in_transit')) AS active_jobs, "
            "COUNT(*) FILTER (WHERE provider_id = %s AND status = 'delivered') AS delivered_jobs, "
            "COALESCE(SUM(estimated_cost) FILTER (WHERE provider_id = %s AND status IN ('accepted', 'in_transit', 'delivered')), 0) AS est_earnings "
            "FROM transport_requests",
            (provider_id, provider_id, provider_id),
        )
        open_requests = fetch_all(
            "SELECT t.transport_request_id, t.pickup_location, t.destination, "
            "t.estimated_cost, t.created_at, h.quantity, h.unit, c.crop_name, u.full_name AS farmer_name "
            "FROM transport_requests t "
            "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "JOIN users u ON u.user_id = h.farmer_id "
            "WHERE t.status = 'requested' "
            "ORDER BY t.created_at DESC LIMIT 6"
        )
        my_jobs = fetch_all(
            "SELECT t.transport_request_id, t.pickup_location, t.destination, "
            "t.estimated_cost, t.status, t.created_at, h.quantity, h.unit, c.crop_name, u.full_name AS farmer_name "
            "FROM transport_requests t "
            "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "JOIN users u ON u.user_id = h.farmer_id "
            "WHERE t.provider_id = %s "
            "ORDER BY t.created_at DESC LIMIT 6",
            (provider_id,),
        )
    except DatabaseUnavailable:
        return {
            "user": user,
            "data_source": "demo",
            "profile": None,
            "kpis": {
                "open_pickups": 0,
                "active_jobs": 0,
                "delivered_jobs": 0,
                "est_earnings": 0,
            },
            "open_requests": [],
            "my_jobs": [],
            "activity": [{"text": "Database unreachable — unable to load transport queue.", "time": "—"}],
        }

    activity = [
        {
            "text": f"Dispatch T-{j['transport_request_id']}: {j['crop_name']} ({j['pickup_location']} -> {j['destination']}) — {j['status'].replace('_', ' ')}",
            "time": j["created_at"].strftime("%d %b %Y"),
        }
        for j in my_jobs[:4]
    ] or [{"text": "No accepted deliveries yet. Claim an open pickup request below.", "time": "—"}]

    return {
        "user": user,
        "data_source": "live",
        "profile": profile,
        "kpis": {
            "open_pickups": int(stats["open_pickups"]),
            "active_jobs": int(stats["active_jobs"]),
            "delivered_jobs": int(stats["delivered_jobs"]),
            "est_earnings": int(round(float(stats["est_earnings"]))),
        },
        "open_requests": open_requests,
        "my_jobs": my_jobs,
        "activity": activity,
    }


def _admin_dashboard_context(user):
    """Build Platform Administrator dashboard context."""
    try:
        user_counts = fetch_all(
            "SELECT role, COUNT(*) AS n FROM users GROUP BY role ORDER BY role"
        )
        produce_totals = fetch_one(
            "SELECT COALESCE(SUM(quantity), 0) AS total_kg, "
            "COALESCE(SUM(quantity) FILTER (WHERE status = 'available'), 0) AS available_kg "
            "FROM harvest_records"
        )
        market_counts = fetch_one(
            "SELECT "
            "(SELECT COUNT(*) FROM buyer_requests WHERE request_status = 'open') AS open_buyers, "
            "(SELECT COUNT(*) FROM transport_requests WHERE status IN ('requested', 'accepted', 'in_transit')) AS active_transport"
        )
        risk_row = fetch_one(
            "SELECT AVG(latest.risk_score) AS avg_score FROM ("
            "  SELECT DISTINCT ON (harvest_id) risk_score "
            "  FROM spoilage_assessments "
            "  ORDER BY harvest_id, assessment_date DESC, assessment_id DESC"
            ") latest"
        )
        recent_harvests = fetch_all(
            "SELECT h.harvest_id, c.crop_name, h.quantity, h.unit, h.harvest_date, h.status, u.full_name AS farmer_name "
            "FROM harvest_records h "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "JOIN users u ON u.user_id = h.farmer_id "
            "ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 6"
        )
        recent_transport = fetch_all(
            "SELECT t.transport_request_id, c.crop_name, t.pickup_location, t.destination, t.status, t.created_at "
            "FROM transport_requests t "
            "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "ORDER BY t.created_at DESC LIMIT 5"
        )
        market_prices, prices_source = _fetch_market_prices()
    except DatabaseUnavailable:
        return {
            "user": user,
            "data_source": "demo",
            "prices_source": "demo",
            "kpis": {
                "total_users": 0,
                "total_produce_kg": 0,
                "available_inventory_kg": 0,
                "open_buyers": 0,
                "active_transport": 0,
                "spoilage_risk_percent": None,
                "spoilage_risk_level": "Unavailable",
            },
            "role_counts": {},
            "recent_harvests": [],
            "recent_transport": [],
            "market_prices": DEMO_MARKET_PRICES,
        }

    role_counts = {row["role"]: int(row["n"]) for row in user_counts}
    total_users = sum(role_counts.values())
    risk_percent, risk_level = _risk_summary(risk_row["avg_score"])

    return {
        "user": user,
        "data_source": "live",
        "prices_source": prices_source,
        "kpis": {
            "total_users": total_users,
            "total_produce_kg": int(produce_totals["total_kg"]),
            "available_inventory_kg": int(produce_totals["available_kg"]),
            "open_buyers": int(market_counts["open_buyers"]),
            "active_transport": int(market_counts["active_transport"]),
            "spoilage_risk_percent": risk_percent,
            "spoilage_risk_level": risk_level,
        },
        "role_counts": role_counts,
        "recent_harvests": recent_harvests,
        "recent_transport": recent_transport,
        "market_prices": market_prices,
    }


@main_bp.route("/")
def home():
    """3D animated welcome landing page leading to account login."""
    return render_template("index.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Role-specific dashboard tailored to farmer, buyer, transport, or admin."""
    user = get_current_user()
    role = user["role"]

    if role == "buyer":
        return render_template("dashboards/buyer.html", **_buyer_dashboard_context(user))
    if role == "transport":
        return render_template("dashboards/transport.html", **_transport_dashboard_context(user))
    if role == "admin":
        return render_template("dashboards/admin.html", **_admin_dashboard_context(user))

    return render_template("dashboards/farmer.html", **_farmer_dashboard_context(user))


@main_bp.route("/health")
def health():
    """
    Health-check endpoint. Always returns JSON so monitoring tools
    (and you, in the browser) can confirm the app is alive.
    """
    db = check_database()
    overall = "ok" if db["status"] in ("connected", "unavailable") else "error"
    return jsonify({"status": overall, "database": db}), 200
