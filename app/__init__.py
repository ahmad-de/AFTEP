from flask import Flask
from flask_login import LoginManager
from flask_wtf import CSRFProtect

from config import Config
from .models import User, db, ensure_core_schema, ensure_superuser
from .translations import BASE_TRANSLATIONS

csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = "admin_login"


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    if app.config.get("TESTING"):
        test_config = test_config or {}
        if "OPENAI_API_KEY" not in test_config:
            app.config["OPENAI_API_KEY"] = ""
        if "MAIL_USERNAME" not in test_config:
            app.config["MAIL_USERNAME"] = ""
        if "MAIL_PASSWORD" not in test_config:
            app.config["MAIL_PASSWORD"] = ""

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    app.context_processor(_template_config)

    from . import routes
    routes.init_app(app)

    with app.app_context():
        db.create_all()
        ensure_core_schema(app.config["SUPERUSER_COMPANY_ID"])
        ensure_superuser(app.config["SUPERUSER_COMPANY_ID"])

    return app


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def _template_config():
    from flask import current_app

    return {
        "support_email": current_app.config.get("SUPPORT_EMAIL", ""),
        "base_translations": BASE_TRANSLATIONS,
        "translations": {"en": {}, "ur": {}},
        "dynamic_translations": {},
        "openai_translation_enabled": bool(current_app.config.get("OPENAI_API_KEY")),
    }


@login_manager.unauthorized_handler
def handle_unauthorized():
    from flask import flash, redirect, url_for

    flash("Please sign in to continue.", "error")
    return redirect(url_for("admin_login"))
