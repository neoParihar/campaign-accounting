import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask


def configure_logging(app: Flask):
    """Configure logging for the Flask application."""
    # If running in debug mode, Flask already logs to console;
    # we'll just add a rotating file handler for persistence.
    log_level = logging.DEBUG if app.debug else logging.INFO
    app.logger.setLevel(log_level)

    # Ensure logs directory exists
    log_dir = os.path.join(app.root_path, "..", "logs")
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, "app.log")

    file_handler = RotatingFileHandler(
        log_file, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(log_level)

    # Avoid adding multiple handlers if configure_logging gets called again
    if not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers):
        app.logger.addHandler(file_handler)

    # Example startup log
    app.logger.info("Logging initialized (level=%s)", logging.getLevelName(log_level))