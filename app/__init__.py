# __init__.py
import os
from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, session
from .routes import main
from .api_features import features_api
from . import site_config as site_cfg

load_dotenv()


def create_app():
    app = Flask(__name__)

    # Configuration
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-for-local")
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Register blueprints
    app.register_blueprint(main)
    app.register_blueprint(features_api)

    # Jinja globals
    def _is_admin():
        user_id = session.get("user_id")
        if not user_id:
            return False
        admin_ids = os.environ.get("ADMIN_USER_IDS", "")
        if not admin_ids:
            return False
        return user_id in [uid.strip() for uid in admin_ids.split(",") if uid.strip()]

    app.jinja_env.globals["is_authenticated"] = lambda: bool(session.get("user_id"))
    app.jinja_env.globals["is_admin"] = _is_admin
    app.jinja_env.globals["config"] = site_cfg

    # Security headers
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Error handlers
    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template("errors/500.html"), 500

    return app
