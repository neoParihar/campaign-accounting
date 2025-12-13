import os
from flask import Flask

from .config import config_map
from .extensions import db, migrate, csrf  # ⬅ add csrf


def create_app(config_name: str | None = None) -> Flask:
    if config_name is None:
        config_name = os.environ.get("FLASK_CONFIG", "development")

    app = Flask(__name__, instance_relative_config=False)

    # Load configuration
    config_class = config_map.get(config_name, config_map["development"])
    app.config.from_object(config_class)

    # Debug print (no password)
    db_uri = app.config.get("SQLALCHEMY_DATABASE_URI")

    if not db_uri:
        print("WARNING: SQLALCHEMY_DATABASE_URI is not set")
    else:
        if config_class.DB_PASSWORD:
            uri_no_pw = db_uri.replace(config_class.DB_PASSWORD, "****")
        else:
            uri_no_pw = db_uri
        print("Using SQLALCHEMY_DATABASE_URI:", uri_no_pw)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)  # ⬅ enable CSRF protection

    from . import models  # noqa: F401

    # Register blueprints
    from .blueprints.main import bp as main_bp
    from .blueprints.candidates import bp as candidates_bp
    from .blueprints.committees import bp as committees_bp
    from .blueprints.contributions import bp as contributions_bp
    from .blueprints.reports import bp as reports_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(candidates_bp, url_prefix="/candidates")
    app.register_blueprint(committees_bp, url_prefix="/committees")
    app.register_blueprint(contributions_bp, url_prefix="/contributions")
    app.register_blueprint(reports_bp, url_prefix="/reports")

    # Error handlers + logging (next sections)
    from .errors import register_error_handlers

    register_error_handlers(app)

    from .logging_config import configure_logging

    configure_logging(app)

    return app

