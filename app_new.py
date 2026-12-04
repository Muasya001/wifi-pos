
from flask import Flask, redirect, url_for

from config import Config

from extensions import db, csrf, login_manager, limiter

from models import User, Package, Purchase, Router

from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.customers import customers_bp
from routes.packages import packages_bp
from routes.purchases import purchases_bp
from routes.routers import routers_bp
from routes.vouchers import vouchers_bp
from routes.customer_management import customer_management_bp
from routes.staff_management import staff_management_bp
from routes.manager import manager_bp
from routes.attendant import attendant_bp
from routes.staff_settings import staff_settings_bp


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def create_app():
    app = Flask(__name__)

    app.config.from_object(Config)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(packages_bp)
    app.register_blueprint(purchases_bp)
    app.register_blueprint(routers_bp)
    app.register_blueprint(vouchers_bp)
    app.register_blueprint(customer_management_bp)
    app.register_blueprint(staff_management_bp)
    app.register_blueprint(manager_bp)
    app.register_blueprint(attendant_bp)
    app.register_blueprint(staff_settings_bp)

    with app.app_context():
        db.create_all()

    @app.route("/")
    def home():
        return redirect(url_for("auth.login"))

    @app.errorhandler(403)
    def forbidden(error):
        return "Access denied.", 403

    @app.errorhandler(404)
    def not_found(error):
        return "Page not found.", 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5001)
