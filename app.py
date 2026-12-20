"""
AgriTrace — application entry point (Phase 2).

Run with:  python app.py
Then open: http://127.0.0.1:5000

The create_app() factory pattern is used so tests and future
blueprints can build the app cleanly.
"""

from flask import Flask

from config import Config
from routes.auth import auth_bp, get_current_user
from routes.harvest import harvest_bp
from routes.main import main_bp
from routes.marketplace import marketplace_bp
from routes.prices import prices_bp
from routes.analytics import analytics_bp
from routes.spoilage import spoilage_bp
from routes.transport import transport_bp


def create_app():
    """Build and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register blueprints — one per feature area.
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(harvest_bp)
    app.register_blueprint(prices_bp)
    app.register_blueprint(marketplace_bp)
    app.register_blueprint(transport_bp)
    app.register_blueprint(spoilage_bp)
    app.register_blueprint(analytics_bp)

    # Make the logged-in user available in every template as
    # `current_user` (None when logged out). Templates use it to
    # switch the navbar between Login/Get Started and Dashboard/Logout.
    @app.context_processor
    def inject_current_user():
        return {"current_user": get_current_user()}

    # Jinja filter: format NUMERIC quantities nicely (320.00 -> "320").
    @app.template_filter("fmt_qty")
    def fmt_qty(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return value
        return str(int(number)) if number.is_integer() else str(number)

    return app


app = create_app()


if __name__ == "__main__":
    # host="0.0.0.0" makes the app reachable on your local network too.
    # debug=True gives helpful error pages while developing.
    app.run(host="0.0.0.0", port=5000, debug=Config.DEBUG)
