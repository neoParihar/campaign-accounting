from flask import render_template


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found_error(error):
        # You can log here if you want as well
        app.logger.warning("404 error at %s", getattr(error, "description", ""))
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error("500 error: %s", error, exc_info=True)
        # Optionally rollback any failed db session
        try:
            from .extensions import db
            db.session.rollback()
        except Exception:
            pass
        return render_template("errors/500.html"), 500