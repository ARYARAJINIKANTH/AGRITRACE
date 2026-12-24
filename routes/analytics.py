"""
AgriTrace — analytics routes (Phase 5 + role-specific chart endpoints).

- /analytics                   charts + market map page (login required)
- /api/analytics/inventory     JSON: available kg per crop (farmer-scoped, or platform-wide for non-farmers)
- /api/analytics/harvests      JSON: harvest count + kg per month (farmer-scoped, or platform-wide for non-farmers)
- /api/analytics/buyer         JSON: requested kg by crop for the logged-in buyer
- /api/analytics/transport     JSON: transport job counts by status for the logged-in provider
"""

from flask import Blueprint, jsonify, render_template

from database.db import DatabaseUnavailable, fetch_all, fetch_one
from routes.auth import get_current_user, login_required

analytics_bp = Blueprint("analytics", __name__)

# Approximate demo coordinates for known markets (for the Leaflet map).
MARKET_LOCATIONS = [
    {"name": "Coimbatore Uzhavar Sandhai", "lat": 11.0168, "lng": 76.9558},
    {"name": "Gandhipuram Market", "lat": 11.0110, "lng": 76.9560},
    {"name": "Mettupalayam Market", "lat": 11.3020, "lng": 76.9380},
    {"name": "Erode Market", "lat": 11.3410, "lng": 77.7170},
    {"name": "Pollachi Market", "lat": 10.6600, "lng": 77.0050},
]


@analytics_bp.route("/analytics")
@login_required
def analytics_page():
    """Analytics dashboard: charts + market map."""
    user = get_current_user()
    try:
        crops = fetch_all(
            "SELECT crop_id, crop_name FROM crops ORDER BY crop_name"
        )
    except DatabaseUnavailable:
        crops = []

    return render_template(
        "analytics.html", user=user, crops=crops, markets=MARKET_LOCATIONS
    )


@analytics_bp.route("/api/analytics/inventory")
@login_required
def inventory_api():
    """JSON: available inventory (kg) per crop (own for farmer, platform-wide for other roles)."""
    user = get_current_user()
    try:
        if user["role"] == "farmer":
            rows = fetch_all(
                "SELECT c.crop_name, COALESCE(SUM(h.quantity), 0) AS kg "
                "FROM crops c LEFT JOIN harvest_records h "
                "ON h.crop_id = c.crop_id AND h.status = 'available' "
                "AND h.farmer_id = %s "
                "GROUP BY c.crop_id, c.crop_name HAVING COALESCE(SUM(h.quantity), 0) > 0 "
                "ORDER BY kg DESC",
                (user["user_id"],),
            )
        else:
            rows = fetch_all(
                "SELECT c.crop_name, COALESCE(SUM(h.quantity), 0) AS kg "
                "FROM crops c LEFT JOIN harvest_records h "
                "ON h.crop_id = c.crop_id AND h.status = 'available' "
                "GROUP BY c.crop_id, c.crop_name HAVING COALESCE(SUM(h.quantity), 0) > 0 "
                "ORDER BY kg DESC"
            )
    except DatabaseUnavailable:
        return jsonify({"error": "database unavailable"}), 503

    return jsonify([
        {"crop": row["crop_name"], "kg": float(row["kg"])} for row in rows
    ])


@analytics_bp.route("/api/analytics/harvests")
@login_required
def harvests_api():
    """JSON: harvest count and total kg per month (own for farmer, platform-wide for other roles)."""
    user = get_current_user()
    try:
        if user["role"] == "farmer":
            rows = fetch_all(
                "SELECT TO_CHAR(harvest_date, 'YYYY-MM') AS month, "
                "COUNT(*) AS batches, COALESCE(SUM(quantity), 0) AS kg "
                "FROM harvest_records WHERE farmer_id = %s "
                "GROUP BY month ORDER BY month",
                (user["user_id"],),
            )
        else:
            rows = fetch_all(
                "SELECT TO_CHAR(harvest_date, 'YYYY-MM') AS month, "
                "COUNT(*) AS batches, COALESCE(SUM(quantity), 0) AS kg "
                "FROM harvest_records "
                "GROUP BY month ORDER BY month"
            )
    except DatabaseUnavailable:
        return jsonify({"error": "database unavailable"}), 503

    return jsonify([
        {"month": row["month"], "batches": int(row["batches"]), "kg": float(row["kg"])}
        for row in rows
    ])


@analytics_bp.route("/api/analytics/buyer")
@login_required
def buyer_api():
    """JSON: buyer's requested quantity per crop (or platform-wide demand for admin)."""
    user = get_current_user()
    try:
        if user["role"] == "buyer":
            rows = fetch_all(
                "SELECT c.crop_name, COALESCE(SUM(r.requested_quantity), 0) AS kg "
                "FROM buyer_requests r JOIN crops c ON c.crop_id = r.crop_id "
                "WHERE r.buyer_id = %s "
                "GROUP BY c.crop_name ORDER BY kg DESC",
                (user["user_id"],),
            )
        else:
            rows = fetch_all(
                "SELECT c.crop_name, COALESCE(SUM(r.requested_quantity), 0) AS kg "
                "FROM buyer_requests r JOIN crops c ON c.crop_id = r.crop_id "
                "GROUP BY c.crop_name ORDER BY kg DESC"
            )
    except DatabaseUnavailable:
        return jsonify({"error": "database unavailable"}), 503

    return jsonify([
        {"crop": row["crop_name"], "kg": float(row["kg"])} for row in rows
    ])


@analytics_bp.route("/api/analytics/transport")
@login_required
def transport_api():
    """JSON: transport request counts by status for provider (or platform-wide)."""
    user = get_current_user()
    try:
        if user["role"] == "transport":
            profile = fetch_one(
                "SELECT provider_id FROM transport_providers WHERE user_id = %s",
                (user["user_id"],),
            )
            pid = profile["provider_id"] if profile else -1
            rows = fetch_all(
                "SELECT status, COUNT(*) AS count "
                "FROM transport_requests "
                "WHERE status = 'requested' OR provider_id = %s "
                "GROUP BY status ORDER BY status",
                (pid,),
            )
        else:
            rows = fetch_all(
                "SELECT status, COUNT(*) AS count "
                "FROM transport_requests GROUP BY status ORDER BY status"
            )
    except DatabaseUnavailable:
        return jsonify({"error": "database unavailable"}), 503

    return jsonify([
        {"status": row["status"].replace("_", " ").capitalize(), "count": int(row["count"])}
        for row in rows
    ])
