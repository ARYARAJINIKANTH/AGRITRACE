"""
AgriTrace — transport routes (Phase 4).

- /transport                  farmers: my transport requests ·
                              transport users: my profile + open requests ·
                              admins: everything
- /transport/profile          create/edit provider profile (transport / admin)
- /transport/new              farmer requests transport for one of their harvests
- POST /transport/<id>/accept provider accepts a request (assigns themselves)
- POST /transport/<id>/status provider updates progress (in_transit/delivered)

Cost estimate: a transparent placeholder heuristic (quantity × ₹3/kg)
until real distance-based costing arrives with maps in Phase 5.
"""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.db import DatabaseUnavailable, execute, fetch_all, fetch_one
from routes.auth import get_current_user, login_required, role_required

transport_bp = Blueprint("transport", __name__)

VALID_TRANSPORT_STATUSES = ("requested", "accepted", "in_transit", "delivered", "cancelled")
COST_PER_KG = 3  # placeholder heuristic — see module docstring


def _get_profile(user_id):
    """Provider profile for a user, or None."""
    return fetch_one(
        "SELECT * FROM transport_providers WHERE user_id = %s", (user_id,)
    )


@transport_bp.route("/transport")
@login_required
def transport_list():
    """Role-based transport dashboard."""
    user = get_current_user()
    profile = None
    requests_list = []
    try:
        if user["role"] == "transport":
            profile = _get_profile(user["user_id"])
            # Open requests (any farmer) + my accepted ones.
            requests_list = fetch_all(
                "SELECT t.transport_request_id, t.pickup_location, t.destination, "
                "t.estimated_cost, t.status, t.created_at, "
                "h.quantity, h.unit, c.crop_name, u.full_name AS farmer_name, "
                "t.provider_id "
                "FROM transport_requests t "
                "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "JOIN users u ON u.user_id = h.farmer_id "
                "WHERE t.status = 'requested' OR t.provider_id = %s "
                "ORDER BY t.created_at DESC",
                (profile["provider_id"] if profile else -1,),
            )
        elif user["role"] == "admin":
            requests_list = fetch_all(
                "SELECT t.transport_request_id, t.pickup_location, t.destination, "
                "t.estimated_cost, t.status, t.created_at, "
                "h.quantity, h.unit, c.crop_name, u.full_name AS farmer_name "
                "FROM transport_requests t "
                "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "JOIN users u ON u.user_id = h.farmer_id "
                "ORDER BY t.created_at DESC"
            )
        else:  # farmer / buyer — own requests (farmers only have them)
            requests_list = fetch_all(
                "SELECT t.transport_request_id, t.pickup_location, t.destination, "
                "t.estimated_cost, t.status, t.created_at, "
                "h.quantity, h.unit, c.crop_name "
                "FROM transport_requests t "
                "JOIN harvest_records h ON h.harvest_id = t.harvest_id "
                "JOIN crops c ON c.crop_id = h.crop_id "
                "WHERE h.farmer_id = %s ORDER BY t.created_at DESC",
                (user["user_id"],),
            )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")

    return render_template(
        "transport/list.html", requests_list=requests_list, user=user, profile=profile
    )


@transport_bp.route("/transport/profile", methods=["GET", "POST"])
@login_required
@role_required("transport", "admin")
def transport_profile():
    """Create or edit the transport provider profile."""
    user = get_current_user()
    try:
        profile = _get_profile(user["user_id"])
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("transport.transport_list"))

    if request.method == "POST":
        vehicle_type = request.form.get("vehicle_type", "").strip() or None
        operating_location = request.form.get("operating_location", "").strip() or None
        availability = request.form.get("availability") == "on"
        try:
            capacity = float(request.form.get("capacity", ""))
        except ValueError:
            capacity = None

        if capacity is not None and capacity <= 0:
            flash("Capacity must be greater than zero.", "error")
            return render_template("transport/profile.html", profile=profile)

        try:
            if profile is None:
                execute(
                    "INSERT INTO transport_providers "
                    "(user_id, vehicle_type, capacity, availability, operating_location) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (user["user_id"], vehicle_type, capacity, availability, operating_location),
                )
            else:
                execute(
                    "UPDATE transport_providers SET vehicle_type = %s, capacity = %s, "
                    "availability = %s, operating_location = %s WHERE user_id = %s",
                    (vehicle_type, capacity, availability, operating_location, user["user_id"]),
                )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("transport/profile.html", profile=profile)

        flash("Transport profile saved successfully.", "success")
        return redirect(url_for("transport.transport_list"))

    return render_template("transport/profile.html", profile=profile)


@transport_bp.route("/transport/new", methods=["GET", "POST"])
@login_required
@role_required("farmer", "admin")
def transport_new():
    """Farmer requests transport for one of their harvests."""
    user = get_current_user()

    try:
        if user["role"] == "admin":
            harvests = fetch_all(
                "SELECT h.harvest_id, h.quantity, h.unit, c.crop_name "
                "FROM harvest_records h JOIN crops c ON c.crop_id = h.crop_id "
                "WHERE h.status IN ('stored', 'available') ORDER BY h.harvest_date DESC"
            )
        else:
            harvests = fetch_all(
                "SELECT h.harvest_id, h.quantity, h.unit, c.crop_name "
                "FROM harvest_records h JOIN crops c ON c.crop_id = h.crop_id "
                "WHERE h.farmer_id = %s AND h.status IN ('stored', 'available') "
                "ORDER BY h.harvest_date DESC",
                (user["user_id"],),
            )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        harvests = []

    if request.method == "POST":
        try:
            harvest_id = int(request.form.get("harvest_id", ""))
        except ValueError:
            harvest_id = None
        pickup = request.form.get("pickup_location", "").strip() or None
        destination = request.form.get("destination", "").strip() or None

        harvest = next((h for h in harvests if h["harvest_id"] == harvest_id), None)
        if harvest is None:
            flash("Please choose one of your harvests.", "error")
            return render_template("transport/form.html", harvests=harvests)
        if not pickup or not destination:
            flash("Please enter pickup and destination locations.", "error")
            return render_template("transport/form.html", harvests=harvests)

        estimated_cost = round(float(harvest["quantity"]) * COST_PER_KG, 2)
        try:
            execute(
                "INSERT INTO transport_requests "
                "(harvest_id, pickup_location, destination, estimated_cost) "
                "VALUES (%s, %s, %s, %s)",
                (harvest_id, pickup, destination, estimated_cost),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("transport/form.html", harvests=harvests)

        flash(f"Transport requested. Placeholder estimate: ₹{estimated_cost:.0f} (distance-based costing arrives in Phase 5).", "success")
        return redirect(url_for("transport.transport_list"))

    return render_template("transport/form.html", harvests=harvests)


@transport_bp.route("/transport/<int:request_id>/accept", methods=["POST"])
@login_required
@role_required("transport", "admin")
def transport_accept(request_id):
    """Provider accepts a request and becomes the assigned provider."""
    user = get_current_user()
    try:
        profile = _get_profile(user["user_id"])
        if profile is None:
            flash("Please create your transport profile first.", "error")
            return redirect(url_for("transport.transport_profile"))
        affected = execute(
            "UPDATE transport_requests SET provider_id = %s, status = 'accepted' "
            "WHERE transport_request_id = %s AND status = 'requested'",
            (profile["provider_id"], request_id),
        )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("transport.transport_list"))

    if affected == 0:
        flash("Transport request is no longer open.", "error")
    else:
        flash("Transport request accepted.", "success")
    return redirect(url_for("transport.transport_list"))


@transport_bp.route("/transport/<int:request_id>/status", methods=["POST"])
@login_required
@role_required("transport", "admin")
def transport_status(request_id):
    """Provider updates the delivery status of an accepted request."""
    user = get_current_user()
    new_status = request.form.get("status", "")
    if new_status not in VALID_TRANSPORT_STATUSES:
        flash("Invalid status.", "error")
        return redirect(url_for("transport.transport_list"))

    try:
        if user["role"] == "admin":
            affected = execute(
                "UPDATE transport_requests SET status = %s "
                "WHERE transport_request_id = %s",
                (new_status, request_id),
            )
        else:
            profile = _get_profile(user["user_id"])
            if profile is None:
                flash("Transport profile not found.", "error")
                return redirect(url_for("transport.transport_list"))
            affected = execute(
                "UPDATE transport_requests SET status = %s "
                "WHERE transport_request_id = %s AND provider_id = %s",
                (new_status, request_id, profile["provider_id"]),
            )
    except DatabaseUnavailable:
        flash("Database is not available right now.", "error")
        return redirect(url_for("transport.transport_list"))

    if affected == 0:
        flash("Transport request not found or not assigned to you.", "error")
    else:
        flash("Transport status updated.", "success")
    return redirect(url_for("transport.transport_list"))
