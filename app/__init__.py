import locale

from flask import Flask
from sqlalchemy import create_engine

from config import Config

try:
    locale.setlocale(locale.LC_ALL, "pt_BR.UTF-8")
except locale.Error:
    locale.setlocale(locale.LC_ALL, "Portuguese_Brazil.1252")

db_engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Filtro Jinja para formatação de moeda
    def scale_and_format_currency(value, scale="milhares", is_percent=False):
        if value is None:
            return "N/A"
        try:
            value = float(value)
            if is_percent:
                return f"{locale.format_string('%.2f', value, grouping=True)}%"
            if scale == "reais":
                value *= 1000
            elif scale == "milhoes":
                value /= 1000
            return f"R$ {locale.format_string('%.2f', value, grouping=True)}"
        except (ValueError, TypeError):
            return value

    app.jinja_env.filters["scale_and_format_currency"] = scale_and_format_currency

    # Registrar Blueprints (rotas)
    from app.routes.formula_routes import formula_bp
    from app.routes.main_routes import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(formula_bp)

    return app
