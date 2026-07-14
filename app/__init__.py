# __init__.py
import os
from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, session
from .routes import main
from .api_features import features_api
from .skill_room_api import skillroom_api
from . import site_config as site_cfg
from .auth import is_admin as _check_admin, migrate_admin_roles

load_dotenv()


def create_app():
    app = Flask(__name__)

    # Configuration
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise RuntimeError("SECRET_KEY environment variable is required. Set it in .env file.")
    app.secret_key = secret_key
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Register blueprints
    app.register_blueprint(main)
    app.register_blueprint(features_api)
    app.register_blueprint(skillroom_api)

    # One-time admin migration: ensures at least one admin exists in DB.
    # On first run, reads ADMIN_EMAIL env var and promotes/creates the admin.
    # After first run, this is a no-op. Admin management is fully database-driven.
    try:
        migrated = migrate_admin_roles()
        if migrated > 0:
            print("[Auth] Admin account provisioned from ADMIN_EMAIL env var.")
    except Exception as e:
        print(f"[Auth] Admin migration skipped: {e}")

    # Jinja globals
    app.jinja_env.globals["is_authenticated"] = lambda: bool(session.get("user_id"))
    app.jinja_env.globals["is_admin"] = _check_admin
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
