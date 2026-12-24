"""
AgriTrace — spoilage analysis routes (Phase 4).

- /spoilage                  latest assessment per harvest + assess buttons
- POST /spoilage/<id>/assess run the model on one harvest and save the result

The model itself lives in services/spoilage.py (rule-based v1).
"""

from flask import Blueprint, flash, redirect, render_template, url_for

from database.db import DatabaseUnavailable, execute_returning, fetch_all, fetch_one
from routes.auth import get_current_user, login_required, role_required
from services.spoilage import assess_spoilage

spoilage_bp = Blueprint("spoilage", __name__)


def _get_harvests_with_assessments(user):
    """Farmer's harvests (or all for admins) with their latest assessment."""
    if user["role"] == "admin":
        harvests = fetch_all(
            "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, h.status, "
            "h.expected_shelf_life, h.storage_type, h.quality_grade, "
            "c.crop_name, c.typical_shelf_life_days, u.full_name AS farmer_name "
            "FROM harvest_records h "
            "JOIN crops c ON c.crop_id = h.crop_id "
            "JOIN users u ON u.user_id = h.farmer_id "
            "ORDER BY h.harvest_date DESC"
        )
    else:
        harvests = fetch_all(
            "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, h.status, "
            "h.expected_shelf_life, h.storage_type, h.quality_grade, "
            "c.crop_name, c.typical_shelf_life_days "
            "FROM harvest_records h JOIN crops c ON c.crop_id = h.crop_id "
            "WHERE h.farmer_id = %s ORDER BY h.harvest_date DESC",
            (user["user_id"],),
        )

    # Latest assessment per harvest (one extra query, kept simple).
    for harvest in harvests:
        harvest["assessment"] = fetch_one(
            "SELECT risk_score, risk_level, assessment_date, recommendation "
            "FROM spoilage_assessments WHERE harvest_id = %s "
            "ORDER BY assessment_date DESC, assessment_id DESC LIMIT 1",
            (harvest["harvest_id"],),
        )
    return harvests


@spoilage_bp.route("/spoilage")
@login_required
def spoilage_list():
    """Spoilage risk overview for the farmer's harvests."""
    user = get_current_user()
    try:
        harvests = _get_harvests_with_assessments(user)
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        harvests = []

    return render_template("spoilage/list.html", harvests=harvests, user=user)


@spoilage_bp.route("/spoilage/<int:harvest_id>/assess", methods=["POST"])
@login_required
@role_required("farmer", "admin")
def spoilage_assess(harvest_id):
    """Run the spoilage model on one harvest and save the assessment."""
    user = get_current_user()
    try:
        harvest = fetch_one(
            "SELECT h.*, c.typical_shelf_life_days FROM harvest_records h "
            "JOIN crops c ON c.crop_id = h.crop_id WHERE h.harvest_id = %s",
            (harvest_id,),
        )
        if harvest is None:
            flash("Harvest record not found.", "error")
            return redirect(url_for("spoilage.spoilage_list"))
        if user["role"] != "admin" and harvest["farmer_id"] != user["user_id"]:
            flash("You can only assess your own harvests.", "error")
            return redirect(url_for("spoilage.spoilage_list"))

        result = assess_spoilage(harvest)
        execute_returning(
            "INSERT INTO spoilage_assessments "
            "(harvest_id, risk_score, risk_level, factors, recommendation) "
            "VALUES (%s, %s, %s, %s::jsonb, %s) RETURNING assessment_id",
            (
                harvest_id, result["risk_score"], result["risk_level"],
                _factors_json(result["factors"]), result["recommendation"],
            ),
        )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("spoilage.spoilage_list"))

    flash("Spoilage risk assessed successfully.", "success")
    return redirect(url_for("spoilage.spoilage_list"))


def _factors_json(factors):
    """Serialise the factors dict to a JSON string for the JSONB column."""
    import json

    return json.dumps(factors)
