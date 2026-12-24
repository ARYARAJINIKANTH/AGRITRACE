"""
AgriTrace — market price routes (Phase 3).

- /prices          price comparison page (all logged-in users)
- /prices/new      record a new price observation (farmer / admin)
- /api/prices/trend JSON price history for one crop (used by charts)

The comparison page shows the latest price per crop + market and
highlights the best-paying market for each crop.
"""

from datetime import date

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from database.db import DatabaseUnavailable, execute, execute_returning, fetch_all, fetch_one
from routes.auth import get_current_user, login_required, role_required
from routes.harvest import _get_or_create_crop, _get_crops

prices_bp = Blueprint("prices", __name__)


@prices_bp.route("/prices")
@login_required
def price_list():
    """Price comparison: latest price per crop + market, best market highlighted."""
    try:
        # Latest price for every crop + market combination.
        rows = fetch_all(
            "SELECT c.crop_name, p.market_name, p.location, p.price_per_unit, "
            "p.recorded_date, p.source "
            "FROM market_prices p JOIN crops c ON c.crop_id = p.crop_id "
            "WHERE (p.crop_id, p.market_name, p.recorded_date) IN ("
            "  SELECT crop_id, market_name, MAX(recorded_date) "
            "  FROM market_prices GROUP BY crop_id, market_name"
            ") "
            "ORDER BY c.crop_name, p.price_per_unit DESC"
        )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        rows = []

    # Group by crop and find the best (highest) price per crop.
    crops = {}
    for row in rows:
        crops.setdefault(row["crop_name"], []).append(row)
    best = {
        name: max(entries, key=lambda r: float(r["price_per_unit"]))
        for name, entries in crops.items()
    }

    return render_template("prices/list.html", crops=crops, best=best)


@prices_bp.route("/prices/new", methods=["GET", "POST"])
@login_required
@role_required("farmer", "admin")
def price_new():
    """Record a new market price observation."""
    if request.method == "POST":
        crop_name = request.form.get("crop_name", "").strip()
        market_name = request.form.get("market_name", "").strip()
        location = request.form.get("location", "").strip() or None
        source = request.form.get("source", "").strip() or None
        date_raw = request.form.get("recorded_date", "").strip()

        try:
            price = float(request.form.get("price_per_unit", ""))
        except ValueError:
            price = None

        if not crop_name or not market_name:
            flash("Please enter the crop and market name.", "error")
            return render_template("prices/form.html", crops=_get_crops())
        if price is None or price < 0:
            flash("Price must be a number (0 or more).", "error")
            return render_template("prices/form.html", crops=_get_crops())
        try:
            recorded_date = date.fromisoformat(date_raw) if date_raw else date.today()
        except ValueError:
            flash("Please choose a valid date.", "error")
            return render_template("prices/form.html", crops=_get_crops())

        try:
            crop_id = _get_or_create_crop(crop_name)
            execute(
                "INSERT INTO market_prices "
                "(crop_id, market_name, location, price_per_unit, recorded_date, source) "
                "VALUES (%s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (crop_id, market_name, recorded_date) "
                "DO UPDATE SET price_per_unit = EXCLUDED.price_per_unit, "
                "location = EXCLUDED.location, source = EXCLUDED.source",
                (crop_id, market_name, location, price, recorded_date, source),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("prices/form.html", crops=_get_crops())

        flash("Market price recorded successfully.", "success")
        return redirect(url_for("prices.price_list"))

    return render_template("prices/form.html", crops=_get_crops())


@prices_bp.route("/api/prices/trend")
@login_required
def price_trend():
    """
    JSON: price history for one crop (latest price per market per day).
    Used by the Phase 5 analytics charts. Pass ?crop_id=3
    """
    crop_id = request.args.get("crop_id", type=int)
    if crop_id is None:
        return jsonify({"error": "crop_id is required"}), 400
    try:
        rows = fetch_all(
            "SELECT recorded_date, market_name, price_per_unit "
            "FROM market_prices WHERE crop_id = %s "
            "ORDER BY recorded_date ASC",
            (crop_id,),
        )
    except DatabaseUnavailable:
        return jsonify({"error": "database unavailable"}), 503

    return jsonify([
        {
            "date": row["recorded_date"].isoformat(),
            "market": row["market_name"],
            "price": float(row["price_per_unit"]),
        }
        for row in rows
    ])
