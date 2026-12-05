"""Commuter Carpool Board - Flask application factory."""
import os
from pathlib import Path

from flask import Flask

from . import db, services

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        DATABASE=os.environ.get("CARPOOL_DB", str(PROJECT_ROOT / "instance" / "carpool.db")),
        CSRF_ENABLED=True,
        ADMIN_EMAIL="admin@campus.test",
        ADMIN_PASSWORD="admin123",
    )
    if config:
        app.config.update(config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    conn = db.connect(app.config["DATABASE"])
    db.init_schema(conn)
    services.ensure_admin(conn, app.config["ADMIN_EMAIL"], app.config["ADMIN_PASSWORD"])
    if os.environ.get("CARPOOL_SEED_DEMO") == "1":
        from .seed import seed_demo
        seed_demo(conn)
    conn.close()

    app.teardown_appcontext(db.close_db)

    from .routes import bp
    app.register_blueprint(bp)
    return app
