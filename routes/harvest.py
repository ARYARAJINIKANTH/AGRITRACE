"""
AgriTrace — harvest management routes (Phase 2).

Farmers (and admins) can:
- list their harvest records          GET  /harvest
- register a new harvest              GET+POST /harvest/new
- edit one of their records           GET+POST /harvest/<id>/edit
- delete one of their records         POST /harvest/<id>/delete

Ownership rule: a farmer can only edit/delete their OWN records.
Admins can view all records (read-only list).
"""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.db import DatabaseUnavailable, execute, execute_returning, fetch_all, fetch_one, get_connection
from routes.auth import get_current_user, login_required, role_required

harvest_bp = Blueprint("harvest", __name__)

VALID_GRADES = ("A", "B", "C")
VALID_STATUSES = ("stored", "available", "reserved", "sold", "spoiled")


def _get_crops():
    """All crops for the form dropdown (empty list if DB is down)."""
    try:
        return fetch_all("SELECT crop_id, crop_name FROM crops ORDER BY crop_name")
    except DatabaseUnavailable:
        return []


def _get_or_create_crop(crop_name):
    """
    Return the crop_id for a crop name, creating the crop row if needed.
    This lets farmers register a harvest for a crop that isn't in the
    catalogue yet, without a separate admin step.
    """
    row = fetch_one("SELECT crop_id FROM crops WHERE LOWER(crop_name) = LOWER(%s)", (crop_name,))
    if row:
        return row["crop_id"]
    created = execute_returning(
        "INSERT INTO crops (crop_name) VALUES (%s) RETURNING crop_id",
        (crop_name,),
    )
    return created["crop_id"]


def _parse_harvest_form():
    """
    Read and validate the harvest form.
    Returns (data_dict, error_message). Exactly one of them is useful:
    if error_message is set, data_dict may be incomplete.
    """
    crop_name = request.form.get("crop_name", "").strip()
    quantity_raw = request.form.get("quantity", "").strip()
    unit = request.form.get("unit", "").strip() or "kg"
    harvest_date_raw = request.form.get("harvest_date", "").strip()
    quality_grade = request.form.get("quality_grade", "").strip() or None
    storage_type = request.form.get("storage_type", "").strip() or None
    storage_location = request.form.get("storage_location", "").strip() or None
    shelf_raw = request.form.get("expected_shelf_life", "").strip()
    status = request.form.get("status", "stored")

    if not crop_name:
        return None, "Please enter the crop name."
    try:
        quantity = float(quantity_raw)
    except ValueError:
        return None, "Quantity must be a number (e.g. 320)."
    if quantity <= 0:
        return None, "Quantity must be greater than zero."
    try:
        harvest_date = date.fromisoformat(harvest_date_raw)
    except ValueError:
        return None, "Please choose a valid harvest date."
    if quality_grade and quality_grade not in VALID_GRADES:
        return None, "Quality grade must be A, B or C."
    if status not in VALID_STATUSES:
        return None, "Please choose a valid status."
    expected_shelf_life = None
    if shelf_raw:
        try:
            expected_shelf_life = int(shelf_raw)
        except ValueError:
            return None, "Expected shelf life must be a whole number of days."
        if expected_shelf_life <= 0:
            return None, "Expected shelf life must be greater than zero."

    data = {
        "crop_name": crop_name,
        "quantity": quantity,
        "unit": unit,
        "harvest_date": harvest_date,
        "quality_grade": quality_grade,
        "storage_type": storage_type,
        "storage_location": storage_location,
        "expected_shelf_life": expected_shelf_life,
        "status": status,
    }
    return data, None


@harvest_bp.route("/harvest")
@login_required
def harvest_list():
    """List harvest records — own records for farmers, all for admins, available produce for buyers/transport."""
    user = get_current_user()
    try:
        if user["role"] == "admin":
            records = fetch_all(
                "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, "
                "h.quality_grade, h.storage_type, h.storage_location, h.status, "
                "c.crop_name, u.full_name AS farmer_name "
                "FROM harvest_records h "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "JOIN users u ON u.user_id = h.farmer_id "
                "ORDER BY h.harvest_date DESC, h.harvest_id DESC"
            )
        elif user["role"] == "farmer":
            records = fetch_all(
                "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, "
                "h.quality_grade, h.storage_type, h.storage_location, h.status, "
                "c.crop_name "
                "FROM harvest_records h "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "WHERE h.farmer_id = %s "
                "ORDER BY h.harvest_date DESC, h.harvest_id DESC",
                (user["user_id"],),
            )
        else:
            records = fetch_all(
                "SELECT h.harvest_id, h.quantity, h.unit, h.harvest_date, "
                "h.quality_grade, h.storage_type, h.storage_location, h.status, "
                "c.crop_name, u.full_name AS farmer_name "
                "FROM harvest_records h "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "JOIN users u ON u.user_id = h.farmer_id "
                "WHERE h.status = 'available' "
                "ORDER BY h.harvest_date DESC, h.harvest_id DESC"
            )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        records = []

    return render_template("harvest/list.html", records=records, user=user)


@harvest_bp.route("/harvest/new", methods=["GET", "POST"])
@login_required
@role_required("farmer", "admin")
def harvest_new():
    """Register a new harvest record."""
    user = get_current_user()

    if request.method == "POST":
        data, error = _parse_harvest_form()
        if error:
            flash(error, "error")
            return render_template(
                "harvest/form.html", crops=_get_crops(), record=None,
                grades=VALID_GRADES, statuses=VALID_STATUSES,
            )
        try:
            crop_id = _get_or_create_crop(data["crop_name"])
            execute(
                "INSERT INTO harvest_records "
                "(farmer_id, crop_id, quantity, unit, harvest_date, quality_grade, "
                " storage_type, storage_location, expected_shelf_life, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    user["user_id"], crop_id, data["quantity"], data["unit"],
                    data["harvest_date"], data["quality_grade"], data["storage_type"],
                    data["storage_location"], data["expected_shelf_life"], data["status"],
                ),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template(
                "harvest/form.html", crops=_get_crops(), record=None,
                grades=VALID_GRADES, statuses=VALID_STATUSES,
            )
        flash("Harvest record added successfully.", "success")
        return redirect(url_for("harvest.harvest_list"))

    return render_template(
        "harvest/form.html", crops=_get_crops(), record=None,
        grades=VALID_GRADES, statuses=VALID_STATUSES,
    )


def _get_owned_record(harvest_id):
    """
    Fetch a harvest record only if the current user owns it
    (admins may fetch any record). Returns None if not found/not owned.
    """
    user = get_current_user()
    record = fetch_one(
        "SELECT h.*, c.crop_name FROM harvest_records h "
        "JOIN crops c ON c.crop_id = h.crop_id WHERE h.harvest_id = %s",
        (harvest_id,),
    )
    if record is None:
        return None
    if user["role"] != "admin" and record["farmer_id"] != user["user_id"]:
        return None
    return record


@harvest_bp.route("/harvest/<int:harvest_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("farmer", "admin")
def harvest_edit(harvest_id):
    """Edit one of the farmer's own harvest records."""
    try:
        record = _get_owned_record(harvest_id)
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("harvest.harvest_list"))

    if record is None:
        flash("Harvest record not found.", "error")
        return redirect(url_for("harvest.harvest_list"))

    if request.method == "POST":
        data, error = _parse_harvest_form()
        if error:
            flash(error, "error")
            return render_template(
                "harvest/form.html", crops=_get_crops(), record=record,
                grades=VALID_GRADES, statuses=VALID_STATUSES,
            )
        try:
            crop_id = _get_or_create_crop(data["crop_name"])
            execute(
                "UPDATE harvest_records SET crop_id = %s, quantity = %s, unit = %s, "
                "harvest_date = %s, quality_grade = %s, storage_type = %s, "
                "storage_location = %s, expected_shelf_life = %s, status = %s "
                "WHERE harvest_id = %s",
                (
                    crop_id, data["quantity"], data["unit"], data["harvest_date"],
                    data["quality_grade"], data["storage_type"], data["storage_location"],
                    data["expected_shelf_life"], data["status"], harvest_id,
                ),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template(
                "harvest/form.html", crops=_get_crops(), record=record,
                grades=VALID_GRADES, statuses=VALID_STATUSES,
            )
        flash("Harvest record updated successfully.", "success")
        return redirect(url_for("harvest.harvest_list"))

    return render_template(
        "harvest/form.html", crops=_get_crops(), record=record,
        grades=VALID_GRADES, statuses=VALID_STATUSES,
    )


@harvest_bp.route("/harvest/<int:harvest_id>/delete", methods=["POST"])
@login_required
@role_required("farmer", "admin")
def harvest_delete(harvest_id):
    """Delete one of the farmer's own harvest records (POST only)."""
    try:
        record = _get_owned_record(harvest_id)
        if record is None:
            flash("Harvest record not found.", "error")
            return redirect(url_for("harvest.harvest_list"))
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM spoilage_assessments WHERE harvest_id = %s", (harvest_id,))
                cur.execute("DELETE FROM transport_requests WHERE harvest_id = %s", (harvest_id,))
                cur.execute("DELETE FROM harvest_records WHERE harvest_id = %s", (harvest_id,))
            conn.commit()
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("harvest.harvest_list"))

    flash("Harvest record deleted.", "info")
    return redirect(url_for("harvest.harvest_list"))
