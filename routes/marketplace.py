"""
AgriTrace — buyer marketplace routes (Phase 3).

Buyers post what they want to buy; farmers browse open requests to
discover demand for their crops.

- /buyers                 buyers: my requests · farmers/admins: all open requests
- /buyers/new             post a new request (buyer / admin)
- /buyers/<id>/edit       edit own request (buyer / admin)
- /buyers/<id>/delete     delete own request (POST only)
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.db import DatabaseUnavailable, execute, fetch_all, fetch_one
from routes.auth import get_current_user, login_required, role_required
from routes.harvest import _get_or_create_crop, _get_crops

marketplace_bp = Blueprint("marketplace", __name__)

VALID_REQUEST_STATUSES = ("open", "matched", "fulfilled", "cancelled")


def _get_owned_request(request_id):
    """Fetch a buyer request only if the current user owns it (admins: any)."""
    user = get_current_user()
    row = fetch_one(
        "SELECT r.*, c.crop_name, u.full_name AS buyer_name "
        "FROM buyer_requests r "
        "JOIN crops c ON c.crop_id = r.crop_id "
        "JOIN users u ON u.user_id = r.buyer_id "
        "WHERE r.request_id = %s",
        (request_id,),
    )
    if row is None:
        return None
    if user["role"] != "admin" and row["buyer_id"] != user["user_id"]:
        return None
    return row


@marketplace_bp.route("/buyers")
@login_required
def request_list():
    """Buyers see their own requests; farmers/admins see all open requests."""
    user = get_current_user()
    try:
        if user["role"] == "buyer":
            requests_list = fetch_all(
                "SELECT r.request_id, r.requested_quantity, r.offered_price, "
                "r.delivery_location, r.request_status, r.created_at, c.crop_name "
                "FROM buyer_requests r JOIN crops c ON c.crop_id = r.crop_id "
                "WHERE r.buyer_id = %s ORDER BY r.created_at DESC",
                (user["user_id"],),
            )
        else:
            requests_list = fetch_all(
                "SELECT r.request_id, r.requested_quantity, r.offered_price, "
                "r.delivery_location, r.request_status, r.created_at, "
                "c.crop_name, u.full_name AS buyer_name "
                "FROM buyer_requests r "
                "JOIN crops c ON c.crop_id = r.crop_id "
                "JOIN users u ON u.user_id = r.buyer_id "
                "WHERE r.request_status = 'open' ORDER BY r.created_at DESC"
            )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        requests_list = []

    return render_template("marketplace/list.html", requests_list=requests_list, user=user)


@marketplace_bp.route("/buyers/new", methods=["GET", "POST"])
@login_required
@role_required("buyer", "admin")
def request_new():
    """Post a new buyer request."""
    user = get_current_user()

    if request.method == "POST":
        crop_name = request.form.get("crop_name", "").strip()
        delivery_location = request.form.get("delivery_location", "").strip() or None

        offered_raw = request.form.get("offered_price", "").strip()
        try:
            quantity = float(request.form.get("requested_quantity", ""))
        except ValueError:
            quantity = None
        if offered_raw == "":
            offered = None
        else:
            try:
                offered = float(offered_raw)
            except ValueError:
                flash("Offered price must be a valid number.", "error")
                return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)

        if not crop_name:
            flash("Please enter the crop you want to buy.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)
        if quantity is None or quantity <= 0:
            flash("Requested quantity must be a number greater than zero.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)
        if offered is not None and offered < 0:
            flash("Offered price cannot be negative.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)

        try:
            crop_id = _get_or_create_crop(crop_name)
            execute(
                "INSERT INTO buyer_requests "
                "(buyer_id, crop_id, requested_quantity, offered_price, delivery_location) "
                "VALUES (%s, %s, %s, %s, %s)",
                (user["user_id"], crop_id, quantity, offered, delivery_location),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)

        flash("Buyer request posted successfully.", "success")
        return redirect(url_for("marketplace.request_list"))

    return render_template("marketplace/form.html", crops=_get_crops(), record=None, statuses=VALID_REQUEST_STATUSES)


@marketplace_bp.route("/buyers/<int:request_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("buyer", "admin")
def request_edit(request_id):
    """Edit one of the buyer's own requests (including status)."""
    try:
        record = _get_owned_request(request_id)
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("marketplace.request_list"))

    if record is None:
        flash("Buyer request not found.", "error")
        return redirect(url_for("marketplace.request_list"))

    if request.method == "POST":
        crop_name = request.form.get("crop_name", "").strip()
        delivery_location = request.form.get("delivery_location", "").strip() or None
        status = request.form.get("request_status", "open")

        offered_raw = request.form.get("offered_price", "").strip()
        try:
            quantity = float(request.form.get("requested_quantity", ""))
        except ValueError:
            quantity = None
        if offered_raw == "":
            offered = None
        else:
            try:
                offered = float(offered_raw)
            except ValueError:
                flash("Offered price must be a valid number.", "error")
                return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)

        if not crop_name or quantity is None or quantity <= 0:
            flash("Please enter a crop and a quantity greater than zero.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)
        if offered is not None and offered < 0:
            flash("Offered price cannot be negative.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)
        if status not in VALID_REQUEST_STATUSES:
            flash("Please choose a valid status.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)

        try:
            crop_id = _get_or_create_crop(crop_name)
            execute(
                "UPDATE buyer_requests SET crop_id = %s, requested_quantity = %s, "
                "offered_price = %s, delivery_location = %s, request_status = %s "
                "WHERE request_id = %s",
                (crop_id, quantity, offered, delivery_location, status, request_id),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)

        flash("Buyer request updated successfully.", "success")
        return redirect(url_for("marketplace.request_list"))

    return render_template("marketplace/form.html", crops=_get_crops(), record=record, statuses=VALID_REQUEST_STATUSES)


@marketplace_bp.route("/buyers/<int:request_id>/delete", methods=["POST"])
@login_required
@role_required("buyer", "admin")
def request_delete(request_id):
    """Delete one of the buyer's own requests (POST only)."""
    try:
        record = _get_owned_request(request_id)
        if record is None:
            flash("Buyer request not found.", "error")
            return redirect(url_for("marketplace.request_list"))
        execute("DELETE FROM buyer_requests WHERE request_id = %s", (request_id,))
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("marketplace.request_list"))

    flash("Buyer request deleted.", "info")
    return redirect(url_for("marketplace.request_list"))
