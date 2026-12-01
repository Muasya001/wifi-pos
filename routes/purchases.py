
import secrets

from flask import (
    Blueprint,
    redirect,
    url_for,
    flash,
    session
)

from extensions import db
from models.package import Package
from models.purchase import Purchase


purchases_bp = Blueprint("purchases", __name__)


def get_guest_id():
    if "guest_id" not in session:
        session["guest_id"] = secrets.token_urlsafe(32)

    return session["guest_id"]


@purchases_bp.route(
    "/customer/package/<int:package_id>/purchase",
    methods=["POST"]
)
def purchase_package(package_id):

    package = db.session.get(Package, package_id)

    if package is None or not package.is_active:
        flash("This WiFi package is unavailable.", "error")
        return redirect(url_for("customers.dashboard"))

    guest_id = get_guest_id()

    purchase = Purchase(
        user_id=None,
        guest_id=guest_id,
        package_id=package.id,
        package_name=package.name,
        amount=package.price,
        duration_value=package.duration_value,
        duration_unit=package.duration_unit,
        status="pending"
    )

    db.session.add(purchase)
    db.session.commit()

    flash(
        f"{package.name} selected successfully. Awaiting payment.",
        "success"
    )

    return redirect(url_for("customers.dashboard"))
