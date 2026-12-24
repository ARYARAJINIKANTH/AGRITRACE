"""
AgriTrace — authentication routes (Phase 2).

Simple session-based login:
- Passwords are hashed with Werkzeug (never stored as plain text).
- On login, the user's id is stored in Flask's signed session cookie.
- `login_required` protects pages; `get_current_user()` returns the
  logged-in user (or None) for templates and other routes.

Roles: farmer, buyer, transport, admin (enforced by the DB CHECK
constraint and the registration form).
"""

from functools import wraps

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import DatabaseUnavailable, execute_returning, fetch_one

auth_bp = Blueprint("auth", __name__)

VALID_ROLES = ("farmer", "buyer", "transport", "admin")


# ── Helpers ─────────────────────────────────────────────────────────────────

def get_current_user():
    """
    Return the logged-in user as a dict, or None.
    Cached on flask.g so we only query the DB once per request.
    """
    if "current_user" not in g:
        user_id = session.get("user_id")
        if user_id is None:
            g.current_user = None
        else:
            try:
                g.current_user = fetch_one(
                    "SELECT user_id, full_name, email, role, location "
                    "FROM users WHERE user_id = %s",
                    (user_id,),
                )
            except DatabaseUnavailable:
                g.current_user = None
    return g.current_user


def login_required(view_func):
    """Decorator: redirect to /login if the user is not logged in."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            flash("Please log in to continue.", "info")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped


def role_required(*roles):
    """
    Decorator factory: only users with one of the given roles may proceed.
    Usage:  @role_required("farmer", "admin")
    Must be used together with (and after) @login_required.
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                flash("Please log in to continue.", "info")
                return redirect(url_for("auth.login"))
            if user["role"] not in roles:
                flash("Your account role cannot access this page.", "error")
                return redirect(url_for("main.dashboard"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


# ── Routes ──────────────────────────────────────────────────────────────────

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """User registration (all four roles; admin is rarely chosen)."""
    if get_current_user() is not None:
        return redirect(url_for("main.dashboard"))

    selected_role = request.args.get("role", "farmer")
    if selected_role not in VALID_ROLES:
        selected_role = "farmer"

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip() or None
        role = request.form.get("role", "farmer")
        location = request.form.get("location", "").strip() or None

        # Basic validation — friendly messages, no silent failures.
        if not full_name or not email or not password:
            flash("Please fill in your name, email and password.", "error")
            return render_template("auth/register.html", roles=VALID_ROLES, selected_role=role)

        if role not in VALID_ROLES:
            flash("Please choose a valid account type.", "error")
            return render_template("auth/register.html", roles=VALID_ROLES, selected_role="farmer")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("auth/register.html", roles=VALID_ROLES, selected_role=role)

        try:
            execute_returning(
                "INSERT INTO users (full_name, email, password_hash, phone, role, location) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id",
                (full_name, email, generate_password_hash(password), phone, role, location),
            )
        except UniqueViolation:
            flash("An account with this email already exists. Please log in.", "error")
            return render_template("auth/register.html", roles=VALID_ROLES, selected_role=role)
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("auth/register.html", roles=VALID_ROLES, selected_role=role)

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("auth.login", role=role))

    return render_template("auth/register.html", roles=VALID_ROLES, selected_role=selected_role)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Log in with email + password."""
    if get_current_user() is not None:
        return redirect(url_for("main.dashboard"))

    selected_role = request.args.get("role", "")
    if selected_role not in VALID_ROLES:
        selected_role = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            user = fetch_one(
                "SELECT user_id, password_hash FROM users WHERE email = %s",
                (email,),
            )
        except DatabaseUnavailable:
            flash("Database is not available right now. Please try again later.", "error")
            return render_template("auth/login.html", selected_role=selected_role)

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("auth/login.html", selected_role=selected_role)

        session.clear()
        session["user_id"] = user["user_id"]
        flash("Welcome back!", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", selected_role=selected_role)


@auth_bp.route("/logout")
def logout():
    """Log out and clear the session."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))
